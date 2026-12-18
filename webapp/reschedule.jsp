<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="medibook.PatientApi" %>
<%@ page import="com.fasterxml.jackson.databind.JsonNode" %>
<%
    if (session.getAttribute("patientId") == null) {
        response.sendRedirect(request.getContextPath() + "/login.jsp");
        return;
    }
    String ctx = request.getContextPath();

    // RescheduleServlet (GET) fills these in. Opened directly, go back to the list.
    JsonNode appointment = (JsonNode) request.getAttribute("appointment");
    JsonNode doctor = (JsonNode) request.getAttribute("doctor");
    JsonNode slots = (JsonNode) request.getAttribute("slots");
    if (appointment == null || doctor == null || slots == null) {
        response.sendRedirect(ctx + "/my-appointments");
        return;
    }
    String id = PatientApi.escapeHtml(appointment.path("appointment_id").asText(""));
%>
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Reschedule | MediBook-16</title>
  <link rel="stylesheet" href="<%= ctx %>/css/auth.css">
  <style>
    .card.wide { width: min(100%, 620px); }
    .slot-list { display: grid; gap: 10px; margin: 0 0 20px; padding: 0; list-style: none; }
    .slot-list label { display: flex; align-items: center; gap: 12px; padding: 12px 14px;
                       border: 1px solid #bdcdd1; border-radius: 8px; cursor: pointer; }
    .slot-list label:hover { border-color: #207b89; background: #f2f9fa; }
    .slot-list input { width: 18px; height: 18px; }
    .slot-list .date { font-weight: 700; }
  </style>
</head>
<body>
<main class="form-panel">
  <div class="card wide">
    <%@ include file="/WEB-INF/doctor-nav.jspf" %>
    <h1>Reschedule appointment #<%= id %></h1>
    <p class="lead">
      With <%= PatientApi.escapeHtml(doctor.path("name").asText("")) %>
      (room <%= PatientApi.escapeHtml(doctor.path("room").asText("")) %>).
      Pick a new time. The price stays the same.
    </p>

    <% if (slots.size() == 0) { %>
      <div class="alert error" role="alert">This doctor has no other free time slots right now.</div>
    <% } else { %>
      <form method="post" action="<%= ctx %>/reschedule">
        <input type="hidden" name="appointment_id" value="<%= id %>">
        <ul class="slot-list">
          <% for (JsonNode s : slots) { %>
            <li>
              <label>
                <input type="radio" name="new_slot_id" required
                       value="<%= PatientApi.escapeHtml(s.path("slot_id").asText("")) %>">
                <span class="date"><%= PatientApi.escapeHtml(s.path("slot_date").asText("")) %></span>
                <span><%= PatientApi.escapeHtml(s.path("start_time").asText("")) %></span>
              </label>
            </li>
          <% } %>
        </ul>
        <button class="btn" type="submit">Move my appointment</button>
      </form>
    <% } %>
    <p class="switch"><a href="<%= ctx %>/my-appointments">Back to my appointments</a></p>
  </div>
</main>
</body>
</html>
