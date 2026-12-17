<%@ page contentType="text/html;charset=UTF-8" import="medibook.PatientApi" %>
<%
    // No login check here on purpose: an error page must always be able to show its message,
    // otherwise an error with no session would redirect to login and the message would be lost.
    String message = (String) request.getAttribute("error");
    boolean signedIn = session.getAttribute("patientId") != null;
    String ctx = request.getContextPath();
%>
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Request failed | MediBook-16</title>
  <link rel="stylesheet" href="<%= ctx %>/css/auth.css">
</head>
<body>
<main class="form-panel">
  <div class="card">
    <h1>Something went wrong</h1>
    <div class="alert error" role="alert">
      <%= PatientApi.escapeHtml(message == null || message.isBlank() ? "Please try again." : message) %>
    </div>
    <% if (signedIn) { %>
      <p class="switch">
        <a href="<%= ctx %>/my-appointments">My appointments</a> &middot;
        <a href="<%= ctx %>/doctors">All doctors</a>
      </p>
    <% } else { %>
      <p class="switch"><a href="<%= ctx %>/login.jsp">Back to login</a></p>
    <% } %>
  </div>
</main>
</body>
</html>
