package medibook;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import medibook.ServiceClient.ApiResult;

import java.io.IOException;
import java.util.HashMap;
import java.util.Map;

/** Lists the logged-in patient's appointments (Patient service -> Appointment service). */
@WebServlet("/my-appointments")
public final class MyAppointmentsServlet extends HttpServlet {
    private static final long serialVersionUID = 1L;

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (!DoctorServlet.signedIn(request, response)) {
            return;
        }
        int patientId = AppSupport.patientId(request);

        try {
            ApiResult result = ServiceClient.get(
                    ServiceConfig.PATIENT_SERVICE_URL + "/api/patients/" + patientId + "/appointments");
            JsonNode list = result.body().path("appointments");
            if (result.statusCode() == HttpServletResponse.SC_OK && list.isArray()) {
                request.setAttribute("appointments", enrich(list));
            } else {
                request.setAttribute("error",
                        ServiceClient.errorMessage(result, "Could not load your appointments."));
            }
        } catch (IOException | InterruptedException | IllegalArgumentException ex) {
            if (ex instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            getServletContext().log("Appointment list request failed", ex);
            request.setAttribute("error", ServiceClient.UNAVAILABLE);
        }

        request.setAttribute("loaded", Boolean.TRUE);
        if (request.getAttribute("error") != null) {
            AppSupport.forwardError(request, response, (String) request.getAttribute("error"));
            return;
        }
        request.getRequestDispatcher("/my-appointments.jsp").forward(request, response);
    }

    /**
     * Appointments only carry doctor_id and slot_id, so add the doctor's name and room and the
     * slot's date and time. Best effort: if the Doctor service fails, the page still shows the list.
     */
    private ArrayNode enrich(JsonNode appointments) throws InterruptedException {
        ArrayNode out = JsonNodeFactory.instance.arrayNode();
        Map<Integer, JsonNode> doctors = new HashMap<>();
        boolean doctorServiceUp = true;

        for (JsonNode appointment : appointments) {
            if (!appointment.isObject()) {
                continue;
            }
            ObjectNode row = ((ObjectNode) appointment).deepCopy();
            if (doctorServiceUp) {
                try {
                    int doctorId = appointment.path("doctor_id").asInt();
                    JsonNode doctor = doctors.get(doctorId);
                    if (doctor == null) {
                        ApiResult d = ServiceClient.get(ServiceConfig.DOCTOR_SERVICE_URL + "/api/doctors/" + doctorId);
                        if (d.statusCode() == HttpServletResponse.SC_OK) {
                            doctor = d.body();
                            doctors.put(doctorId, doctor);
                        }
                    }
                    if (doctor != null) {
                        row.put("doctor_name", doctor.path("name").asText(""));
                        row.put("room", doctor.path("room").asText(""));
                    }
                    ApiResult s = ServiceClient.get(
                            ServiceConfig.DOCTOR_SERVICE_URL + "/api/slots/" + appointment.path("slot_id").asInt());
                    if (s.statusCode() == HttpServletResponse.SC_OK) {
                        row.put("slot_date", s.body().path("slot_date").asText(""));
                        row.put("start_time", s.body().path("start_time").asText(""));
                    }
                } catch (IOException | IllegalArgumentException ex) {
                    getServletContext().log("Could not add doctor details to the list", ex);
                    doctorServiceUp = false; // do not wait 3 s for every remaining row
                }
            }
            out.add(row);
        }
        return out;
    }
}
