<%@ page contentType="text/html;charset=UTF-8" %>
<%
    if (session.getAttribute("patientId") == null) {
        response.sendRedirect(request.getContextPath() + "/login.jsp");
        return;
    }
%>
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>My appointments | MediBook-16</title>
  <link rel="stylesheet" href="<%= request.getContextPath() %>/css/auth.css">
</head>
<body>
<main class="form-panel">
  <div class="card">
    <%@ include file="/WEB-INF/doctor-nav.jspf" %>
    <h1>My appointments</h1>
    <p>Appointment history is not available yet.</p>
  </div>
</main>
</body>
</html>
