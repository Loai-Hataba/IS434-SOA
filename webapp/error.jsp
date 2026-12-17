<%@ page contentType="text/html;charset=UTF-8" import="medibook.PatientApi" %>
<%
    if (session.getAttribute("patientId") == null) {
        response.sendRedirect(request.getContextPath() + "/login.jsp");
        return;
    }
    String message = (String) request.getAttribute("error");
%>
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Request failed | MediBook-16</title>
  <link rel="stylesheet" href="<%= request.getContextPath() %>/css/auth.css">
</head>
<body>
<main class="form-panel">
  <div class="card">
    <h1>Request failed</h1>
    <p role="alert"><%= PatientApi.escapeHtml(message == null ? "Please try again." : message) %></p>
    <%@ include file="/WEB-INF/doctor-nav.jspf" %>
  </div>
</main>
</body>
</html>
