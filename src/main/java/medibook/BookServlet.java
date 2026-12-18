package medibook;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import medibook.ServiceClient.ApiResult;

import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.Map;

/** Calls Appointment "book" and sends the patient to confirmation.jsp. */
@WebServlet("/book")
public final class BookServlet extends HttpServlet {
    private static final long serialVersionUID = 1L;

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (!DoctorServlet.signedIn(request, response)) {
            return;
        }

        int patientId = AppSupport.patientId(request);
        int doctorId = AppSupport.parseId(request.getParameter("doctor_id"));
        int slotId = AppSupport.parseId(request.getParameter("slot_id"));
        String reason = AppSupport.trim(request.getParameter("reason"));

        if (patientId < 0 || doctorId < 0 || slotId < 0) {
            AppSupport.forwardError(request, response, "Please pick a doctor and a time slot first.");
            return;
        }
        if (reason.isEmpty() || reason.length() > 255) {
            AppSupport.forwardError(request, response, "Please give a reason of up to 255 characters.");
            return;
        }

        // Built as a Map and written by Jackson, so a reason like O"Brien cannot break the JSON.
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("patient_id", patientId);
        body.put("doctor_id", doctorId);
        body.put("slot_id", slotId);
        body.put("reason", reason);

        ApiResult result;
        try {
            result = ServiceClient.post(ServiceConfig.APPOINTMENT_SERVICE_URL + "/api/appointments/book", body);
        } catch (IOException | InterruptedException | IllegalArgumentException ex) {
            AppSupport.serviceDown(this, request, response, ex);
            return;
        }

        if (result.statusCode() != HttpServletResponse.SC_CREATED) {
            AppSupport.forwardError(request, response,
                    ServiceClient.errorMessage(result, "The appointment could not be booked."));
            return;
        }

        // confirmation.jsp reads the booking JSON from the session. Redirecting (instead of
        // forwarding) means a page refresh does not book the same slot a second time.
        request.getSession().setAttribute("lastBooking", result.body().toString());
        response.sendRedirect(request.getContextPath() + "/confirmation.jsp");
    }
}
