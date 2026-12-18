package medibook;

import com.fasterxml.jackson.databind.JsonNode;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import medibook.ServiceClient.ApiResult;

import java.io.IOException;
import java.util.Map;

/** Builds the booking summary and price breakdown shown on book.jsp. Saves nothing. */
@WebServlet("/quote")
public final class QuoteServlet extends HttpServlet {
    private static final long serialVersionUID = 1L;

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (!DoctorServlet.signedIn(request, response)) {
            return;
        }

        int doctorId = AppSupport.parseId(request.getParameter("doctor_id"));
        int slotId = AppSupport.parseId(request.getParameter("slot_id"));
        if (doctorId < 0 || slotId < 0) {
            response.sendRedirect(request.getContextPath() + "/doctors");
            return;
        }

        request.setAttribute("doctor_id", doctorId);
        request.setAttribute("slot_id", slotId);
        request.setAttribute("form_reason", AppSupport.trim(request.getParameter("reason")));

        try {
            load(request, doctorId, slotId, AppSupport.patientId(request));
        } catch (IOException | InterruptedException | IllegalArgumentException ex) {
            if (ex instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            getServletContext().log("Quote request failed", ex);
            request.setAttribute("error", ServiceClient.UNAVAILABLE);
        }
        if (request.getAttribute("error") != null) {
            AppSupport.forwardError(request, response, (String) request.getAttribute("error"));
            return;
        }
        request.getRequestDispatcher("/book.jsp").forward(request, response);
    }

    /** Fills the request attributes that book.jsp reads. On a problem it sets "error" and stops. */
    private void load(HttpServletRequest request, int doctorId, int slotId, int patientId)
            throws IOException, InterruptedException {
        ApiResult slot = ServiceClient.get(ServiceConfig.DOCTOR_SERVICE_URL + "/api/slots/" + slotId);
        if (slot.statusCode() != HttpServletResponse.SC_OK) {
            request.setAttribute("error", ServiceClient.errorMessage(slot, "That time slot was not found."));
            return;
        }
        if (slot.body().path("doctor_id").asInt() != doctorId) {
            request.setAttribute("error", "That time slot does not belong to the selected doctor.");
            return;
        }

        ApiResult doctor = ServiceClient.get(ServiceConfig.DOCTOR_SERVICE_URL + "/api/doctors/" + doctorId);
        if (doctor.statusCode() != HttpServletResponse.SC_OK) {
            request.setAttribute("error", ServiceClient.errorMessage(doctor, "Doctor not found."));
            return;
        }

        // The summary is shown even when the price cannot be loaded.
        request.setAttribute("doctorName", doctor.body().path("name").asText(""));
        request.setAttribute("specialty", doctor.body().path("specialty").asText(""));
        request.setAttribute("room", doctor.body().path("room").asText(""));
        request.setAttribute("slotDate", slot.body().path("slot_date").asText(""));
        request.setAttribute("slotTime", slot.body().path("start_time").asText(""));

        if ("BOOKED".equalsIgnoreCase(slot.body().path("status").asText(""))) {
            request.setAttribute("error", "This time slot has just been booked.");
            return;
        }

        ApiResult quote = ServiceClient.post(ServiceConfig.BILLING_SERVICE_URL + "/api/billing/quote",
                Map.of("patient_id", patientId, "doctor_id", doctorId));
        if (quote.statusCode() != HttpServletResponse.SC_OK) {
            request.setAttribute("error", ServiceClient.errorMessage(quote, "Could not calculate the price."));
            return;
        }

        JsonNode q = quote.body();
        JsonNode plan = q.get("insurance_plan");
        request.setAttribute("q_fee", AppSupport.money(q.get("consultation_fee")));
        request.setAttribute("q_discount", AppSupport.money(q.get("loyalty_discount")));
        request.setAttribute("q_plan", plan == null || plan.isNull() ? "" : plan.asText());
        request.setAttribute("q_covered", AppSupport.money(q.get("insurance_covered")));
        request.setAttribute("q_booking", AppSupport.money(q.get("booking_fee")));
        request.setAttribute("q_total", AppSupport.money(q.get("total")));
        request.setAttribute("hasQuote", Boolean.TRUE);
        request.setAttribute("canBook", Boolean.TRUE);
    }
}
