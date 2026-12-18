<%@ page contentType="text/html;charset=UTF-8" import="com.fasterxml.jackson.databind.JsonNode,java.time.LocalDate,java.time.format.DateTimeFormatter,java.util.Locale,medibook.PatientApi" %>
<%
    String ctx = request.getContextPath();
    if (session.getAttribute("patientId") == null) {
        response.sendRedirect(ctx + "/login.jsp?next=doctor");
        return;
    }
    JsonNode doctors = (JsonNode) request.getAttribute("doctors");
    if (doctors == null) {
        request.getRequestDispatcher("/doctor").forward(request, response);
        return;
    }
    JsonNode selected = (JsonNode) request.getAttribute("selected");
    JsonNode visits = (JsonNode) request.getAttribute("visits");
    LocalDate date = (LocalDate) request.getAttribute("date");
    int doctorId = selected == null ? 0 : selected.path("doctor_id").asInt();
%>
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Doctor dashboard | MediBook-16</title>
  <link rel="stylesheet" href="<%= ctx %>/css/auth.css">
  <link rel="stylesheet" href="<%= ctx %>/css/doctor.css">
</head>
<body>
<header><nav><strong>MediBook-16</strong><a href="<%= ctx %>/my-appointments">My appointments</a><a href="<%= ctx %>/doctors">All doctors</a></nav></header>
<main>
  <h1>Doctor dashboard</h1>
  <% if (selected == null) { %>
    <p>No doctors are available.</p>
  <% } else { %>
    <form class="filters" method="get" action="<%= ctx %>/doctor">
      <div class="field">
        <label for="doctor">Doctor</label>
        <select id="doctor" name="doctor_id" required>
          <% for (JsonNode doctor : doctors) {
               int id = doctor.path("doctor_id").asInt(); %>
            <option value="<%= id %>" <%= id == doctorId ? "selected" : "" %>>
              <%= PatientApi.escapeHtml(doctor.path("name").asText()) %> · <%= PatientApi.escapeHtml(doctor.path("specialty").asText()) %>
            </option>
          <% } %>
        </select>
      </div>
      <div class="field">
        <label for="date">Date</label>
        <input type="date" id="date" name="date" required value="<%= date %>">
      </div>
      <button class="btn">View schedule</button>
    </form>
    <section aria-labelledby="schedule">
      <div class="summary">
        <h2 id="schedule"><%= date.format(DateTimeFormatter.ofPattern("EEEE, d MMMM yyyy", Locale.ENGLISH)) %></h2>
        <p><%= PatientApi.escapeHtml(selected.path("name").asText()) %> · Room <%= PatientApi.escapeHtml(selected.path("room").asText()) %></p>
      </div>
      <% if (visits.isEmpty()) { %>
        <p class="empty">No appointments for this date. Choose another date to see more visits.</p>
      <% } else { %>
        <ul>
          <% for (JsonNode visit : visits) {
               String status = visit.path("status").asText();
               int visitId = visit.path("appointment_id").asInt(); %>
            <li>
              <time><%= PatientApi.escapeHtml(visit.path("start_time").asText()) %></time>
              <div class="patient">
                <strong><%= PatientApi.escapeHtml(visit.path("patient_name").asText()) %></strong>
                <span class="hint">Appointment #<%= visitId %></span>
              </div>
              <span class="status" data-status="<%= PatientApi.escapeHtml(status) %>"><%= PatientApi.escapeHtml(status.toLowerCase(Locale.ROOT)) %></span>
              <% if ("CONFIRMED".equals(status)) { %>
                <form method="post" action="<%= ctx %>/doctor">
                  <input type="hidden" name="token" value="<%= session.getAttribute("dashboardToken") %>">
                  <input type="hidden" name="doctor_id" value="<%= doctorId %>">
                  <input type="hidden" name="date" value="<%= date %>">
                  <input type="hidden" name="appointment_id" value="<%= visitId %>">
                  <button class="btn" aria-label="Mark completed for appointment <%= visitId %>">Mark completed</button>
                </form>
              <% } %>
            </li>
          <% } %>
        </ul>
      <% } %>
    </section>
  <% } %>
</main>
</body>
</html>
