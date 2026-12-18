package medibook;

import com.fasterxml.jackson.databind.JsonNode;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import medibook.ServiceClient.ApiResult;

import java.io.IOException;
import java.math.BigDecimal;
import java.math.RoundingMode;

/** Small helpers shared by the servlets that were added in Phase 3. */
final class AppSupport {
    private AppSupport() {
    }

    /** The logged-in patient's id from the session, or -1 if there is none. */
    static int patientId(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        Object value = session == null ? null : session.getAttribute("patientId");
        return parseId(value == null ? null : value.toString());
    }

    /** A positive integer, or -1 when the text is missing or not a positive integer. */
    static int parseId(String text) {
        if (text == null) {
            return -1;
        }
        try {
            int value = Integer.parseInt(text.trim());
            return value > 0 ? value : -1;
        } catch (NumberFormatException ex) {
            return -1;
        }
    }

    static String trim(String text) {
        return text == null ? "" : text.trim();
    }

    /** Every failure goes to error.jsp with a friendly message, never a stack trace. */
    static void forwardError(HttpServletRequest request, HttpServletResponse response, String message)
            throws ServletException, IOException {
        request.setAttribute("error", message);
        request.getRequestDispatcher("/error.jsp").forward(request, response);
    }

    /** A service was down, too slow, or sent something that is not JSON. */
    static void serviceDown(HttpServlet servlet, HttpServletRequest request, HttpServletResponse response,
                            Exception cause) throws ServletException, IOException {
        if (cause instanceof InterruptedException) {
            Thread.currentThread().interrupt();
        }
        servlet.getServletContext().log("Service request failed", cause);
        forwardError(request, response, ServiceClient.UNAVAILABLE);
    }

    /** 135 -> "135.00" (the pages add the currency). */
    static String money(JsonNode node) {
        if (node == null || node.isNull() || node.isMissingNode()) {
            return "0.00";
        }
        try {
            return new BigDecimal(node.asText()).setScale(2, RoundingMode.HALF_UP).toPlainString();
        } catch (NumberFormatException ex) {
            return node.asText();
        }
    }

    record Loaded(JsonNode appointment, String error) {
    }

    /**
     * Loads an appointment and checks that it belongs to the logged-in patient.
     * Someone else's appointment is reported as "not found" so its existence is not revealed.
     */
    static Loaded loadOwnedAppointment(int appointmentId, int patientId) throws IOException, InterruptedException {
        ApiResult result = ServiceClient.get(
                ServiceConfig.APPOINTMENT_SERVICE_URL + "/api/appointments/" + appointmentId);
        if (result.statusCode() != HttpServletResponse.SC_OK) {
            return new Loaded(null, ServiceClient.errorMessage(result, "Appointment not found."));
        }
        if (result.body().path("patient_id").asInt() != patientId) {
            return new Loaded(null, "Appointment " + appointmentId + " not found");
        }
        return new Loaded(result.body(), null);
    }
}
