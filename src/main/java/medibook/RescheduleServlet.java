package medibook;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import medibook.ServiceClient.ApiResult;

import java.io.IOException;
import java.util.Map;

/** F2: move a CONFIRMED appointment to another slot of the same doctor. */
@WebServlet("/reschedule")
public final class RescheduleServlet extends HttpServlet {
    private static final long serialVersionUID = 1L;

    /** GET: show the doctor's other free slots. */
    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (!DoctorServlet.signedIn(request, response)) {
            return;
        }
        int patientId = AppSupport.patientId(request);
        int appointmentId = AppSupport.parseId(request.getParameter("appointment_id"));
        if (appointmentId < 0) {
            response.sendRedirect(request.getContextPath() + "/my-appointments");
            return;
        }

        try {
            AppSupport.Loaded loaded = AppSupport.loadOwnedAppointment(appointmentId, patientId);
            if (loaded.error() != null) {
                AppSupport.forwardError(request, response, loaded.error());
                return;
            }
            JsonNode appointment = loaded.appointment();
            if (!"CONFIRMED".equals(appointment.path("status").asText())) {
                AppSupport.forwardError(request, response, "Only confirmed appointments can be rescheduled.");
                return;
            }

            int doctorId = appointment.path("doctor_id").asInt();
            ApiResult doctor = ServiceClient.get(ServiceConfig.DOCTOR_SERVICE_URL + "/api/doctors/" + doctorId);
            ApiResult slots = ServiceClient.get(ServiceConfig.DOCTOR_SERVICE_URL + "/api/doctors/" + doctorId + "/slots");
            if (doctor.statusCode() != HttpServletResponse.SC_OK) {
                AppSupport.forwardError(request, response, ServiceClient.errorMessage(doctor, "Doctor not found."));
                return;
            }
            if (slots.statusCode() != HttpServletResponse.SC_OK || !slots.body().isArray()) {
                AppSupport.forwardError(request, response, ServiceClient.errorMessage(slots, "Could not load the slots."));
                return;
            }

            int currentSlot = appointment.path("slot_id").asInt();
            ArrayNode free = JsonNodeFactory.instance.arrayNode();
            for (JsonNode slot : slots.body()) {
                boolean booked = "BOOKED".equalsIgnoreCase(slot.path("status").asText(""));
                if (!booked && slot.path("slot_id").asInt() != currentSlot) {
                    free.add(slot);
                }
            }

            request.setAttribute("appointment", appointment);
            request.setAttribute("doctor", doctor.body());
            request.setAttribute("slots", free);
        } catch (IOException | InterruptedException | IllegalArgumentException ex) {
            AppSupport.serviceDown(this, request, response, ex);
            return;
        }
        request.getRequestDispatcher("/reschedule.jsp").forward(request, response);
    }

    /** POST: do the move. */
    @Override
    protected void doPost(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (!DoctorServlet.signedIn(request, response)) {
            return;
        }
        int patientId = AppSupport.patientId(request);
        int appointmentId = AppSupport.parseId(request.getParameter("appointment_id"));
        int newSlotId = AppSupport.parseId(request.getParameter("new_slot_id"));
        if (appointmentId < 0 || newSlotId < 0) {
            AppSupport.forwardError(request, response, "Please choose a new time slot.");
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
                    + "/api/appointments/" + appointmentId + "/reschedule", Map.of("new_slot_id", newSlotId));
        } catch (IOException | InterruptedException | IllegalArgumentException ex) {
            AppSupport.serviceDown(this, request, response, ex);
            return;
        }

        if (result.statusCode() != HttpServletResponse.SC_OK) {
            AppSupport.forwardError(request, response,
                    ServiceClient.errorMessage(result, "The appointment could not be rescheduled."));
            return;
        }
        request.getSession().setAttribute("flash", "Appointment #" + appointmentId + " was rescheduled.");
        response.sendRedirect(request.getContextPath() + "/my-appointments");
    }
}
