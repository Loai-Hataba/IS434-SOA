<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="medibook.PatientApi" %>
<%
    if (session.getAttribute("patientId") == null) {
        response.sendRedirect(request.getContextPath() + "/login.jsp");
        return;
    }
    Object name = session.getAttribute("patientName");
    String patientName = name == null ? "Patient" : PatientApi.escapeHtml(name.toString());
    String ctx = request.getContextPath();
%>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>MediBook-T</title>
  <link rel="stylesheet" href="<%= ctx %>/css/auth.css">
</head>
<body>
<main class="shell">
  <section class="form-panel">
    <div class="card">
      <h1>Welcome, <%= patientName %></h1>
      <p class="lead">You are signed in to your patient account.</p>
    </div>
  </section>
</main>
</body>
</html>