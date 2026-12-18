package medibook;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import medibook.ServiceClient.ApiResult;

import java.io.IOException;

/** Cancels one of the logged-in patient's appointments. */
@WebServlet("/cancel")
public final class CancelServlet extends HttpServlet {
    private static final long serialVersionUID = 1L;

    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (!DoctorServlet.signedIn(request, response)) {
            return;
        }

        int patientId = AppSupport.patientId(request);
        int appointmentId = AppSupport.parseId(request.getParameter("appointment_id"));
        if (appointmentId < 0) {
            AppSupport.forwardError(request, response, "Please choose an appointment to cancel.");
            return;
        }

        ApiResult result;
        try {
            AppSupport.Loaded loaded = AppSupport.loadOwnedAppointment(appointmentId, patientId);
            if (loaded.error() != null) {
                AppSupport.forwardError(request, response, loaded.error());
                return;
            }
            result = ServiceClient.put(ServiceConfig.APPOINTMENT_SERVICE_URL
                    + "/api/appointments/" + appointmentId + "/cancel");
        } catch (IOException | InterruptedException | IllegalArgumentException ex) {
            AppSupport.serviceDown(this, request, response, ex);
            return;
        }

        if (result.statusCode() != HttpServletResponse.SC_OK) {
            AppSupport.forwardError(request, response,
                    ServiceClient.errorMessage(result, "The appointment could not be cancelled."));
            return;
        }

        request.getSession().setAttribute("flash", "Appointment #" + appointmentId + " was cancelled.");
        response.sendRedirect(request.getContextPath() + "/my-appointments");
    }
}
