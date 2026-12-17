<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="medibook.PatientApi" %>
<%!
    // Read a repopulation value set by RegisterServlet after a failed attempt.
    private static String val(jakarta.servlet.http.HttpServletRequest r, String key) {
        Object o = r.getAttribute(key);
        return o == null ? "" : PatientApi.escapeHtml(o.toString());
    }

    private static String sel(String current, String option) {
        return option.equals(current) ? " selected" : "";
    }
%>
<%
    if (session.getAttribute("patientId") != null) {
        response.sendRedirect(request.getContextPath() + "/doctors");
        return;
    }
    String error = (String) request.getAttribute("error");
    String plan = request.getAttribute("form_plan") == null ? "" : (String) request.getAttribute("form_plan");
    String ctx = request.getContextPath();
%>
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Create account – MediBook-16</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="<%= ctx %>/css/auth.css">
</head>
<body>
<div class="shell">

  <!--TODO: This is hard coded -->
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
      <h1>Create your account</h1>
      <p class="lead">It takes a minute. You can book right after.</p>

      <% if (error != null) { %>
        <div class="alert error" role="alert"><%= PatientApi.escapeHtml(error) %></div>
      <% } %>

      <form action="<%= ctx %>/register" method="post">
        <div class="field">
          <label for="name">Full name</label>
          <input id="name" name="name" type="text" autocomplete="name" maxlength="100"
                 value="<%= val(request, "form_name") %>" required autofocus>
        </div>

        <div class="field">
          <label for="email">Email</label>
          <input id="email" name="email" type="email" autocomplete="email" maxlength="100"
                 value="<%= val(request, "form_email") %>" required>
        </div>

        <div class="field">
          <label for="phone">Mobile number</label>
          <input id="phone" name="phone" type="tel" inputmode="numeric" autocomplete="tel"
                 pattern="01[0-9]{9}" maxlength="11" placeholder=" "
                 aria-describedby="phone-hint"
                 title="11 digits, starting with 01"
                 value="<%= val(request, "form_phone") %>" required>
          <span class="hint" id="phone-hint">11 digits, starting with 01. Example: 01012345678</span>
        </div>

        <div class="field">
          <label for="password">Password</label>
          <input id="password" name="password" type="password" autocomplete="new-password"
                 minlength="6" aria-describedby="pw-hint" required>
          <span class="hint" id="pw-hint">At least 6 characters.</span>
        </div>

        <div class="field">
          <label for="insurance_plan_code">Insurance plan</label>
          <select id="insurance_plan_code" name="insurance_plan_code">
            <option value=""<%= sel(plan, "") %>>No insurance</option>
            <option value="BASIC"<%= sel(plan, "BASIC") %>>Basic Health</option>
            <option value="GOLD"<%= sel(plan, "GOLD") %>>Gold Care</option>
            <option value="STAFF"<%= sel(plan, "STAFF") %>>University Staff</option>
          </select>
        </div>

        <button class="btn" type="submit">Create account</button>
      </form>

      <p class="switch">Already registered? <a href="<%= ctx %>/login.jsp">Log in</a></p>
      <p class="switch"><a href="<%= ctx %>/login.jsp?next=doctor">Log in to doctor dashboard</a></p>
    </div>
  </main>

</div>
</body>
</html>
