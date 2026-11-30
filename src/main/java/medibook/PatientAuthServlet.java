package medibook;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;

@WebServlet(urlPatterns = {"/login", "/register"})
public final class PatientAuthServlet extends HttpServlet {
    private static final long serialVersionUID = 1L;
    private static final String PATIENT_SERVICE_URL =
            System.getenv().getOrDefault("PATIENT_SERVICE_URL", "http://localhost:5004");
    private static final ObjectMapper JSON = new ObjectMapper();
    private static final HttpClient HTTP = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        request.setCharacterEncoding("UTF-8");
        if ("/register".equals(request.getServletPath())) {
            register(request, response);
        } else {
            login(request, response);
        }
    }

    private void register(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        Map<String, String> form = new LinkedHashMap<>();
        form.put("name", request.getParameter("name"));
        form.put("email", request.getParameter("email"));
        form.put("phone", request.getParameter("phone"));
        form.put("password", request.getParameter("password"));
        String plan = request.getParameter("insurance_plan_code");
        if (plan != null && !plan.isBlank()) {
            form.put("insurance_plan_code", plan);
        }

        try {
            ApiResponse result = callPatientService("/api/patients/register", form);
            if (result.statusCode() == HttpServletResponse.SC_CREATED) {
                response.sendRedirect(request.getContextPath() + "/login.jsp?registered=1");
                return;
            }
            request.setAttribute("error", errorMessage(result, "Registration failed"));
        } catch (IOException ex) {
            getServletContext().log("Patient registration service request failed", ex);
            request.setAttribute("error", "Patient service is unavailable. Please try again.");
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            getServletContext().log("Patient registration service request was interrupted", ex);
            request.setAttribute("error", "Patient service is unavailable. Please try again.");
        } catch (IllegalArgumentException ex) {
            getServletContext().log("Invalid patient service URL", ex);
            request.setAttribute("error", "Patient service is unavailable. Please try again.");
        }

        request.setAttribute("form_name", form.get("name"));
        request.setAttribute("form_email", form.get("email"));
        request.setAttribute("form_phone", form.get("phone"));
        request.setAttribute("form_plan", plan == null ? "" : plan);
        request.getRequestDispatcher("/register.jsp").forward(request, response);
    }

    private void login(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        Map<String, String> form = new LinkedHashMap<>();
        form.put("email", request.getParameter("email"));
        form.put("password", request.getParameter("password"));

        try {
            ApiResponse result = callPatientService("/api/patients/login", form);
            if (result.statusCode() == HttpServletResponse.SC_OK) {
                JsonNode patientId = result.body().path("patient_id");
                JsonNode patientName = result.body().path("name");
                if (!patientId.canConvertToInt() || !patientName.isTextual()) {
                    getServletContext().log("Patient login service returned an invalid response");
                    request.setAttribute("error", "Patient service returned an invalid response.");
                } else {
                    HttpSession session = request.getSession(true);
                    request.changeSessionId();
                    session.setAttribute("patientId", patientId.intValue());
                    session.setAttribute("patientName", patientName.textValue());
                    response.sendRedirect(request.getContextPath() + "/index.jsp");
                    return;
                }
            } else {
                request.setAttribute("error", errorMessage(result, "Login failed"));
            }
        } catch (IOException ex) {
            getServletContext().log("Patient login service request failed", ex);
            request.setAttribute("error", "Patient service is unavailable. Please try again.");
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            getServletContext().log("Patient login service request was interrupted", ex);
            request.setAttribute("error", "Patient service is unavailable. Please try again.");
        } catch (IllegalArgumentException ex) {
            getServletContext().log("Invalid patient service URL", ex);
            request.setAttribute("error", "Patient service is unavailable. Please try again.");
        }

        request.setAttribute("form_email", form.get("email"));
        request.getRequestDispatcher("/login.jsp").forward(request, response);
    }

    private ApiResponse callPatientService(String path, Map<String, String> body)
            throws IOException, InterruptedException {
        String serviceUrl = PATIENT_SERVICE_URL.endsWith("/")
                ? PATIENT_SERVICE_URL.substring(0, PATIENT_SERVICE_URL.length() - 1)
                : PATIENT_SERVICE_URL;
        HttpRequest serviceRequest = HttpRequest.newBuilder()
                .uri(URI.create(serviceUrl + path))
                .timeout(Duration.ofSeconds(3))
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(JSON.writeValueAsString(body)))
                .build();
        HttpResponse<String> serviceResponse = HTTP.send(
                serviceRequest, HttpResponse.BodyHandlers.ofString());
        JsonNode bodyJson = JSON.readTree(serviceResponse.body());
        if (bodyJson == null || !bodyJson.isObject()) {
            throw new IOException("Patient service returned a non-JSON response");
        }
        return new ApiResponse(serviceResponse.statusCode(), bodyJson);
    }

    private String errorMessage(ApiResponse result, String fallback) {
        String message = result.body().path("error").path("message").asText();
        return message.isBlank() ? fallback : message;
    }

    private record ApiResponse(int statusCode, JsonNode body) {
    }
}
