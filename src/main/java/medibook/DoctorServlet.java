package medibook;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import medibook.ServiceClient.ApiResult;

import java.io.IOException;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

@WebServlet("/doctors")
public final class DoctorServlet extends HttpServlet {
    private static final long serialVersionUID = 1L;

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (!signedIn(request, response)) {
            return;
        }

        String specialty = request.getParameter("specialty");
        if (specialty == null) {
            specialty = "";
        } else {
            specialty = specialty.trim();
        }

        String path = "/api/doctors";
        if (!specialty.isEmpty()) {
            path += "?specialty=" + URLEncoder.encode(specialty, StandardCharsets.UTF_8);
        }

        try {
            ApiResult result = ServiceClient.get(ServiceConfig.DOCTOR_SERVICE_URL + path);
            if (result.statusCode() == HttpServletResponse.SC_OK && result.body().isArray()) {
                request.setAttribute("doctors", result.body());
            } else {
                request.setAttribute("error", ServiceClient.errorMessage(result, "Could not load doctors."));
            }
        } catch (IOException ex) {
            getServletContext().log("Doctor service request failed", ex);
            request.setAttribute("error", ServiceClient.UNAVAILABLE);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            getServletContext().log("Doctor service request was interrupted", ex);
            request.setAttribute("error", ServiceClient.UNAVAILABLE);
        } catch (IllegalArgumentException ex) {
            getServletContext().log("Invalid doctor service URL", ex);
            request.setAttribute("error", ServiceClient.UNAVAILABLE);
        }

        request.setAttribute("specialty", specialty);
        if (request.getAttribute("error") != null) {
            AppSupport.forwardError(request, response, (String) request.getAttribute("error"));
            return;
        }
        request.getRequestDispatcher("/index.jsp").forward(request, response);
    }

    static boolean signedIn(HttpServletRequest request, HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(false);
        if (session == null || session.getAttribute("patientId") == null) {
            response.sendRedirect(request.getContextPath() + "/login.jsp");
            return false;
        }
        return true;
    }
}
