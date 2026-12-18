package medibook;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import medibook.ServiceClient.ApiResult;

import java.io.IOException;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

@WebServlet("/slots")
public final class SlotServlet extends HttpServlet {
    private static final long serialVersionUID = 1L;

    @Override
    protected void doGet(HttpServletRequest request, HttpServletResponse response)
            throws ServletException, IOException {
        if (!DoctorServlet.signedIn(request, response)) {
            return;
        }

        String doctorId = request.getParameter("doctor_id");
        String date = request.getParameter("date");
        if (date == null) {
            date = "";
        } else {
            date = date.trim();
        }
        if (doctorId == null || doctorId.isBlank() || !positiveId(doctorId)) {
            response.sendRedirect(request.getContextPath() + "/doctors");
            return;
        }

        try {
            ApiResult doctor = ServiceClient.get(ServiceConfig.DOCTOR_SERVICE_URL + "/api/doctors/" + doctorId);
            if (doctor.statusCode() != HttpServletResponse.SC_OK) {
                request.setAttribute("error", ServiceClient.errorMessage(doctor, "Doctor not found."));
            } else {
                request.setAttribute("doctor", doctor.body());
                String slotsPath = "/api/doctors/" + doctorId + "/slots";
                if (!date.isEmpty()) {
                    slotsPath += "?date=" + URLEncoder.encode(date, StandardCharsets.UTF_8);
                }
                ApiResult slots = ServiceClient.get(ServiceConfig.DOCTOR_SERVICE_URL + slotsPath);
                if (slots.statusCode() == HttpServletResponse.SC_OK && slots.body().isArray()) {
                    request.setAttribute("slots", slots.body());
                } else {
                    request.setAttribute("error", ServiceClient.errorMessage(slots, "Could not load slots."));
                }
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

        request.setAttribute("doctorId", doctorId);
        request.setAttribute("date", date);
        request.setAttribute("loaded", Boolean.TRUE);
        if (request.getAttribute("error") != null) {
            AppSupport.forwardError(request, response, (String) request.getAttribute("error"));
            return;
        }
        request.getRequestDispatcher("/slots.jsp").forward(request, response);
    }

    static boolean positiveId(String value) {
        try {
            return Integer.parseInt(value) > 0;
        } catch (NumberFormatException ex) {
            return false;
        }
    }
}
