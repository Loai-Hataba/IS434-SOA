<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="medibook.PatientApi" %>
<%@ page import="com.fasterxml.jackson.databind.JsonNode" %>
<%!
    private static String val(JsonNode node, String key) {
        if (node == null || node.isNull()) return "";
        JsonNode v = node.get(key);
        return (v == null || v.isNull()) ? "" : v.asText("");
    }

    private static String safe(JsonNode node, String key) {
        return PatientApi.escapeHtml(val(node, key));
    }
%>
<%
    if (session.getAttribute("patientId") == null) {
        response.sendRedirect(request.getContextPath() + "/login.jsp");
        return;
    }
    String ctx = request.getContextPath();

    // MyAppointmentsServlet forwards here with "loaded" = TRUE and either
    // "appointments" (JSON array) or "error". Opened directly, go through the servlet.
    if (request.getAttribute("loaded") == null) {
        response.sendRedirect(ctx + "/my-appointments");
        return;
    }
    JsonNode appointments = (JsonNode) request.getAttribute("appointments");
    String error = (String) request.getAttribute("error");

    // One-time success message left by CancelServlet before it redirected here.
    String flash = (String) session.getAttribute("flash");
    session.removeAttribute("flash");
%>
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>My appointments | MediBook-16</title>
  <link rel="stylesheet" href="<%= ctx %>/css/auth.css">
  <style>
    .card.wide { width: min(100%, 780px); }
    .appt-list { margin: 0; padding: 0; list-style: none; }
    .appt { display: grid; grid-template-columns: 1fr auto; gap: 8px 16px; align-items: center;
            padding: 18px 0; border-top: 1px solid #dce7e9; }
    .appt:first-child { border-top: 0; }
    .appt h2 { margin: 0 0 4px; font-size: 18px; }
    .appt p { margin: 2px 0; color: #5d737a; }
    .appt .when { color: #17333d; font-weight: 700; }
    .badge { display: inline-block; padding: 5px 12px; border-radius: 20px; background: #edf1f2;
             font-size: 14px; text-transform: capitalize; }
    .badge[data-status="CONFIRMED"] { background: #e1f1fe; color: #174e81; }
    .badge[data-status="COMPLETED"] { background: #dcf5ea; color: #125d43; }
    .badge[data-status="CANCELLED"] { background: #f8d7da; color: #842029; }
    .actions { display: flex; flex-direction: column; align-items: flex-end; gap: 8px; }
    .btn.cancel { width: auto; margin: 0; padding: 9px 16px; color: #842029; background: #fff;
                  border: 1px solid #c9525e; cursor: pointer; }
    .btn.cancel:hover { background: #f8d7da; }
    a.btn.resched { display: inline-block; width: auto; margin: 0; padding: 9px 16px; color: #086572;
                    background: #fff; border: 1px solid #087d89; text-align: center; text-decoration: none; }
    a.btn.resched:hover { background: #e9f8f8; }
    @media (max-width: 560px) {
      .appt { grid-template-columns: 1fr; }
      .actions { align-items: flex-start; }
    }
  </style>
</head>
<body>
<main class="form-panel">
  <div class="card wide">
    <%@ include file="/WEB-INF/doctor-nav.jspf" %>
    <h1>My appointments</h1>

    <% if (flash != null && !flash.isBlank()) { %>
      <div class="alert ok" role="status"><%= PatientApi.escapeHtml(flash) %></div>
    <% } %>

    <% if (error != null) { %>
      <div class="alert error" role="alert"><%= PatientApi.escapeHtml(error) %></div>
    <% } else if (appointments == null || !appointments.isArray() || appointments.size() == 0) { %>
      <p class="lead">You have no appointments yet.</p>
      <p class="switch"><a href="<%= ctx %>/doctors">Find a doctor</a></p>
    <% } else { %>
      <ul class="appt-list">
        <% for (JsonNode a : appointments) {
               String status = val(a, "status");
               String id = val(a, "appointment_id");
               String doctor = val(a, "doctor_name").isEmpty()
                       ? "Doctor #" + val(a, "doctor_id") : val(a, "doctor_name");
               String when = val(a, "slot_date").isEmpty()
                       ? "Slot #" + val(a, "slot_id")
                       : val(a, "slot_date") + " at " + val(a, "start_time");
        %>
        <li class="appt">
          <div>
            <h2>Appointment #<%= PatientApi.escapeHtml(id) %> &middot; <%= PatientApi.escapeHtml(doctor) %></h2>
            <p class="when"><%= PatientApi.escapeHtml(when) %></p>
            <% if (!val(a, "room").isEmpty()) { %><p>Room <%= safe(a, "room") %></p><% } %>
            <% if (!val(a, "reason").isEmpty()) { %><p>Reason: <%= safe(a, "reason") %></p><% } %>
          </div>
          <div class="actions">
            <span class="badge" data-status="<%= PatientApi.escapeHtml(status) %>"><%= PatientApi.escapeHtml(status.toLowerCase()) %></span>
            <% if ("CONFIRMED".equals(status)) { %>
              <a class="btn resched" href="<%= ctx %>/reschedule?appointment_id=<%= PatientApi.escapeHtml(id) %>">Reschedule</a>
              <form method="post" action="<%= ctx %>/cancel"
                    onsubmit="return confirm('Cancel appointment #<%= PatientApi.escapeHtml(id) %>?');">
                <input type="hidden" name="appointment_id" value="<%= PatientApi.escapeHtml(id) %>">
                <button class="btn cancel" type="submit">Cancel</button>
              </form>
            <% } %>
          </div>
        </li>
        <% } %>
      </ul>
    <% } %>
  </div>
</main>
</body>
</html>
