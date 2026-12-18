<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="medibook.PatientApi" %>
<%@ page import="com.fasterxml.jackson.databind.JsonNode" %>
<%
    if (session.getAttribute("patientId") == null) {
        response.sendRedirect(request.getContextPath() + "/login.jsp");
        return;
    }
    if (request.getAttribute("loaded") == null) {
        String query = request.getQueryString();
        response.sendRedirect(request.getContextPath() + "/slots" + (query == null ? "" : "?" + query));
        return;
    }
    String ctx = request.getContextPath();
    String doctorId = request.getAttribute("doctorId") == null ? "" : request.getAttribute("doctorId").toString();
    String date = request.getAttribute("date") == null ? "" : request.getAttribute("date").toString();
    String error = (String) request.getAttribute("error");
    JsonNode doctor = (JsonNode) request.getAttribute("doctor");
    JsonNode slots = (JsonNode) request.getAttribute("slots");
%>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Available slots – MediBook-16</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="<%= ctx %>/css/auth.css">
  <style>
    .card.wide { width: min(100%, 640px); }
    .meta { margin: 0 0 22px; color: #5d737a; }
    .filters { display: flex; gap: 10px; align-items: end; margin: 0 0 22px; }
    .filters .field { flex: 1; margin: 0; }
    .filters .btn { width: auto; margin: 0; padding: 12px 18px; }
    .day-heading { margin: 18px 0 10px; font-size: 18px; }
    .slot-grid { display: flex; flex-wrap: wrap; gap: 10px; margin: 0 0 8px; padding: 0; list-style: none; }
    .slot-grid a { text-decoration: none; }
    .slot-grid a:hover span, .slot-grid a:focus span { border-color: #087d89; background: #e9f8f8; }
    .slot-grid span {
      display: block;
      min-width: 88px;
      padding: 12px 14px;
      border: 1px solid #bdcdd1;
      border-radius: 8px;
      color: #17333d;
      background: #fff;
      font-weight: 700;
      text-align: center;
      text-decoration: none;
    }
  </style>
</head>
<body>
<div class="shell">

  <aside class="brand-panel">
    <p class="brand-name">MediBook-16</p>
    <div>
      <h2 class="brand-line">Pick a time slot.</h2>
      <p class="brand-sub">Times are grouped by date. Choose one to see the price before you book.</p>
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
      <%@ include file="/WEB-INF/doctor-nav.jspf" %>
      <% if (doctor != null) { %>
        <h1><%= PatientApi.escapeHtml(doctor.path("name").asText()) %></h1>
        <p class="meta">
          <%= PatientApi.escapeHtml(doctor.path("specialty").asText()) %>
          · Room <%= PatientApi.escapeHtml(doctor.path("room").asText()) %>
          · <%= PatientApi.money(doctor.path("consultation_fee").asText()) %>
        </p>
        <form class="filters" method="get" action="<%= ctx %>/slots">
          <input type="hidden" name="doctor_id" value="<%= PatientApi.escapeHtml(doctorId) %>">
          <div class="field">
            <label for="date">Date (optional)</label>
            <input id="date" name="date" type="date" value="<%= PatientApi.escapeHtml(date) %>">
          </div>
          <button class="btn" type="submit">Filter</button>
        </form>
      <% } else { %>
        <h1>Available slots</h1>
      <% } %>

      <% if (error != null) { %>
        <div class="alert error" role="alert"><%= PatientApi.escapeHtml(error) %></div>
      <% } %>

      <% if (slots != null && slots.isArray()) { %>
        <% if (slots.isEmpty()) { %>
          <p class="lead">No available slots<%= date.isEmpty() ? "" : " on " + PatientApi.escapeHtml(date) %>.</p>
        <% } else {
             String previousDate = "";
             boolean open = false;
             for (JsonNode slot : slots) {
               String slotDate = slot.path("slot_date").asText();
               if (!slotDate.equals(previousDate)) {
                 if (open) { %>
          </ul>
                 <% }
                 previousDate = slotDate;
                 open = true; %>
          <h2 class="day-heading"><%= PatientApi.escapeHtml(slotDate) %></h2>
          <ul class="slot-grid">
               <% } %>
            <li>
              <a href="<%= ctx %>/quote?doctor_id=<%= PatientApi.escapeHtml(doctorId) %>&amp;slot_id=<%= slot.path("slot_id").asInt() %>"
                 title="Book this time">
                <span><%= PatientApi.escapeHtml(slot.path("start_time").asText()) %></span>
              </a>
            </li>
             <% }
             if (open) { %>
          </ul>
             <% }
           } %>
      <% } %>

    </div>
  </main>

</div>
</body>
</html>
