package medibook;

import com.fasterxml.jackson.databind.JsonNode;
import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import medibook.ServiceClient.ApiResult;

import java.io.IOException;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.UUID;

@WebServlet("/doctor")
public final class DoctorDashboardServlet extends HttpServlet {
    private static final String APPOINTMENTS = ServiceConfig.APPOINTMENT_SERVICE_URL + "/api/appointments";

    @Override
    protected void doGet(HttpServletRequest req, HttpServletResponse res) throws IOException, ServletException {
        dashboard(req, res, false);
    }

    @Override
    protected void doPost(HttpServletRequest req, HttpServletResponse res) throws IOException, ServletException {
        dashboard(req, res, true);
    }

    private void dashboard(HttpServletRequest req, HttpServletResponse res, boolean complete)
            throws IOException, ServletException {
        if (req.getSession(false) == null || req.getSession().getAttribute("patientId") == null) {
            res.sendRedirect(req.getContextPath() + "/login.jsp?next=doctor");
            return;
        }
        res.setHeader("Cache-Control", "no-store");
        var session = req.getSession();
        String token = (String) session.getAttribute("dashboardToken");
        if (complete && (token == null || !token.equals(req.getParameter("token")))) {
            error(req, res, 403, "Please reload the schedule and try again.");
            return;
        }
        if (token == null) session.setAttribute("dashboardToken", UUID.randomUUID().toString());

        String day = req.getParameter("date");
        String id = req.getParameter("doctor_id");
        boolean initial = !complete && day == null && id == null;
        try {
            LocalDate date = initial ? LocalDate.now() : LocalDate.parse(day == null ? "" : day);
            int doctorId = initial ? 0 : Integer.parseInt(id);
            if (!initial && (doctorId < 1 || date.getYear() < 1 || date.getYear() > 9999)) {
                throw new NumberFormatException();
            }

            ApiResult doctors = ServiceClient.get(ServiceConfig.DOCTOR_SERVICE_URL + "/api/doctors");
            if (!validArray(req, res, doctors)) return;
            JsonNode selected = null;
            for (JsonNode doctor : doctors.body()) {
                if (initial || doctor.path("doctor_id").asInt() == doctorId) {
                    selected = doctor;
                    doctorId = doctor.path("doctor_id").asInt();
                    break;
                }
            }
            if (selected == null && !initial) {
                error(req, res, 404, "Doctor not found.");
                return;
            }

            if (selected != null) {
                String query = "?doctor_id=" + doctorId + "&date=" + date;
                ApiResult schedule = ServiceClient.get(APPOINTMENTS + query);
                if (!validArray(req, res, schedule)) return;
                if (complete) {
                    int visitId = Integer.parseInt(req.getParameter("appointment_id"));
                    boolean listed = false;
                    for (JsonNode visit : schedule.body()) {
                        if (visit.path("appointment_id").asInt() == visitId) {
                            listed = true;
                            break;
                        }
                    }
                    if (!listed) {
                        error(req, res, 409, "This appointment is no longer on the selected schedule.");
                        return;
                    }
                    ApiResult result = ServiceClient.put(APPOINTMENTS + "/" + visitId + "/complete");
                    if (result.statusCode() != 200) {
                        error(req, res, result.statusCode(), ServiceClient.errorMessage(result, "Could not complete the visit."));
                        return;
                    }
                    res.sendRedirect(req.getContextPath() + "/doctor" + query);
                    return;
                }
                req.setAttribute("visits", schedule.body());
            }
            req.setAttribute("doctors", doctors.body());
            req.setAttribute("selected", selected);
            req.setAttribute("date", date);
        } catch (NumberFormatException | DateTimeParseException ex) {
            error(req, res, 400, "Choose a valid doctor, date and appointment.");
            return;
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            error(req, res, 503, ServiceClient.UNAVAILABLE);
            return;
        } catch (IOException | IllegalArgumentException ex) {
            getServletContext().log("Dashboard service request failed", ex);
            error(req, res, 503, ServiceClient.UNAVAILABLE);
            return;
        }
        req.getRequestDispatcher("/doctor.jsp").forward(req, res);
    }

    private boolean validArray(HttpServletRequest req, HttpServletResponse res, ApiResult result)
            throws IOException, ServletException {
        if (result.statusCode() == 200 && result.body().isArray()) return true;
        error(req, res, result.statusCode() == 200 ? 502 : result.statusCode(),
                ServiceClient.errorMessage(result, "Could not load the schedule."));
        return false;
    }

    private void error(HttpServletRequest req, HttpServletResponse res, int status, String message)
            throws IOException, ServletException {
        res.setStatus(status);
        req.setAttribute("error", message);
        req.getRequestDispatcher("/error.jsp").forward(req, res);
    }
}
