<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="medibook.PatientApi" %>
<%
    boolean dashboardLogin = "doctor".equals(request.getParameter("next"));
    if (session.getAttribute("patientId") != null) {
        response.sendRedirect(request.getContextPath() + (dashboardLogin ? "/doctor" : "/doctors"));
        return;
    }
    String error = (String) request.getAttribute("error");
    String email = request.getAttribute("form_email") == null ? "" : (String) request.getAttribute("form_email");
    boolean justRegistered = "1".equals(request.getParameter("registered"));
    String ctx = request.getContextPath();
%>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Log in – MediBook-16</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="<%= ctx %>/css/auth.css">
</head>
<body>
<div class="shell">
<!-- TODO : This is hardcoded -->
  <aside class="brand-panel">
    <p class="brand-name">MediBook-16</p>
    <div>
      <h2 class="brand-line">Book your next visit.</h2>
      <p class="brand-sub">Choose a doctor, pick a time slot, and get your confirmation by email and SMS.</p>
    </div>
    <ul class="slots" aria-hidden="true">
      <li>10:00</li>
      <li class="picked">10:30</li>
      <li>11:00</li>
      <li>11:30</li>
    </ul>
  </aside>

  <main class="form-panel">
    <div class="card">
      <h1><%= dashboardLogin ? "Doctor dashboard" : "Log in" %></h1>
      <p class="lead">Use the email you registered with.</p>

      <% if (justRegistered) { %>
        <div class="alert ok" role="status">Account created. Log in to book an appointment.</div>
      <% } %>
      <% if (error != null) { %>
        <div class="alert error" role="alert"><%= PatientApi.escapeHtml(error) %></div>
      <% } %>

      <form action="<%= ctx %>/login" method="post" novalidate>
        <div class="field">
          <label for="email">Email</label>
          <input id="email" name="email" type="email" autocomplete="email"
                 value="<%= PatientApi.escapeHtml(email) %>" required autofocus>
        </div>

        <div class="field">
          <label for="password">Password</label>
          <input id="password" name="password" type="password"
                 autocomplete="current-password" required>
        </div>

        <% if (dashboardLogin) { %>
          <button class="btn" type="submit" name="next" value="doctor">Log in to doctor dashboard</button>
          <p class="switch"><a href="<%= ctx %>/login.jsp">Back to patient login</a></p>
        <% } else { %>
          <button class="btn" type="submit">Log in</button>
          <button class="btn dashboard-login" type="submit" name="next" value="doctor">Log in to doctor dashboard</button>
        <% } %>
      </form>

      <p class="switch">New patient? <a href="<%= ctx %>/register.jsp">Create an account</a></p>
    </div>
  </main>

</div>
</body>
</html>
