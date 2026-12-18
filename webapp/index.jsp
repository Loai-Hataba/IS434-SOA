<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="medibook.PatientApi" %>
<%@ page import="com.fasterxml.jackson.databind.JsonNode" %>
<%!
    private static final String[] SPECIALTIES = {
            "Cardiology", "ENT", "Dermatology", "Pediatrics", "Dentistry"
    };
%>
<%
    if (session.getAttribute("patientId") == null) {
        response.sendRedirect(request.getContextPath() + "/login.jsp");
        return;
    }
    if (request.getAttribute("doctors") == null && request.getAttribute("error") == null) {
        response.sendRedirect(request.getContextPath() + "/doctors");
        return;
    }
    Object name = session.getAttribute("patientName");
    String patientName = name == null ? "Patient" : name.toString();
    String ctx = request.getContextPath();
    String specialty = request.getAttribute("specialty") == null ? "" : request.getAttribute("specialty").toString();
    String error = (String) request.getAttribute("error");
    JsonNode doctors = (JsonNode) request.getAttribute("doctors");
%>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>MediBook-16</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="<%= ctx %>/css/auth.css">
  <style>
    .card.wide { width: min(100%, 640px); }
    .filters { display: flex; gap: 10px; align-items: end; margin: 0 0 22px; }
    .filters .field { flex: 1; margin: 0; }
    .filters .btn { width: auto; margin: 0; padding: 12px 18px; }
    .doctor-list { display: grid; gap: 10px; margin: 0; padding: 0; list-style: none; }
    .doctor-list a {
      display: block;
      padding: 14px 16px;
      border: 1px solid #dce7e9;
      border-radius: 10px;
      color: inherit;
      text-decoration: none;
    }
    .doctor-list a:hover { border-color: #207b89; }
    .doctor-list strong { display: block; margin-bottom: 4px; }
  </style>
</head>
<body>
<div class="shell">

  <aside class="brand-panel">
    <p class="brand-name">MediBook-16</p>
    <div>
      <h2 class="brand-line">Welcome, <%= PatientApi.escapeHtml(patientName) %>.</h2>
      <p class="brand-sub">Pick a doctor to see their available time slots.</p>
    </div>
    <ul class="slots" aria-hidden="true">
      <li>10:00</li>
      <li class="picked">10:30</li>
      <li>11:00</li>
      <li>11:30</li>
    </ul>
  </aside>

  <main class="form-panel">
    <div class="card wide">
      <div class="doctor-nav">
        <h1>Doctors</h1>
        <a href="<%= ctx %>/my-appointments">My appointments</a>
        <a class="dashboard-link" href="<%= ctx %>/doctor">Doctor dashboard</a>
      </div>
      <p class="lead">Choose one to open their available slots.</p>

      <form class="filters" method="get" action="<%= ctx %>/doctors">
        <div class="field">
          <label for="specialty">Specialty</label>
          <select id="specialty" name="specialty">
            <option value="">All specialties</option>
            <% for (String option : SPECIALTIES) { %>
              <option value="<%= option %>"<%= option.equals(specialty) ? " selected" : "" %>><%= option %></option>
            <% } %>
          </select>
        </div>
        <button class="btn" type="submit">Filter</button>
      </form>

      <% if (error != null) { %>
        <div class="alert error" role="alert"><%= PatientApi.escapeHtml(error) %></div>
      <% } %>

      <% if (doctors != null) { %>
        <% if (!doctors.isArray() || doctors.isEmpty()) { %>
          <p class="lead">No doctors<%= specialty.isEmpty() ? "" : " in " + PatientApi.escapeHtml(specialty) %>.</p>
        <% } else { %>
          <ul class="doctor-list">
            <% for (JsonNode item : doctors) { %>
              <li>
                <a href="<%= ctx %>/slots?doctor_id=<%= item.path("doctor_id").asInt() %>">
                  <strong><%= PatientApi.escapeHtml(item.path("name").asText()) %></strong>
                  <%= PatientApi.escapeHtml(item.path("specialty").asText()) %>
                  · Room <%= PatientApi.escapeHtml(item.path("room").asText()) %>
                  · <%= PatientApi.money(item.path("consultation_fee").asText()) %>
                </a>
              </li>
            <% } %>
          </ul>
        <% } %>
      <% } %>
    </div>
  </main>

</div>
</body>
</html>
