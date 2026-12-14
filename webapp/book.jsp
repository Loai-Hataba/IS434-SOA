
<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="medibook.PatientApi" %>

<%!
    // Read a request attribute and escape it for HTML.
    private static String a(jakarta.servlet.http.HttpServletRequest r, String key) {
        Object o = r.getAttribute(key);
        return o == null ? "" : PatientApi.escapeHtml(o.toString());
    }
%>

<%
    // Require a logged-in patient.
    if (session.getAttribute("patientId") == null) {
        response.sendRedirect(request.getContextPath() + "/login.jsp");
        return;
    }

    String ctx = request.getContextPath();

    String error = (String) request.getAttribute("error");

    boolean canBook = Boolean.TRUE.equals(request.getAttribute("canBook"));
    boolean hasQuote = Boolean.TRUE.equals(request.getAttribute("hasQuote"));

    String doctorName = a(request, "doctorName");
    boolean hasDetails = !doctorName.isEmpty();

    String plan = a(request, "q_plan");
    String discount = a(request, "q_discount");
%>

<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">

    <title>Book appointment – MediBook-16</title>

    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Atkinson+Hyperlegible:wght@400;700&display=swap"
          rel="stylesheet">

    <link rel="stylesheet" href="<%= ctx %>/css/auth.css">
    <link rel="stylesheet" href="<%= ctx %>/css/app.css">
</head>

<body>

<header class="topbar">
    <div class="topbar-inner">
        <a class="brand-name" href="<%= ctx %>/doctors">MediBook-16</a>

        <nav>
            <a href="<%= ctx %>/doctors">Doctors</a>
        </nav>
    </div>
</header>

<main class="page">

    <h1>Book your appointment</h1>
    <p class="lead">
        Check the details, tell us why you're visiting, then confirm.
    </p>

    <% if (error != null) { %>
        <div class="alert error" role="alert">
            <%= PatientApi.escapeHtml(error) %>

            <% if (hasDetails) { %>
                <a href="<%= ctx %>/slots.jsp?doctor_id=<%= a(request, "doctor_id") %>">
                    See other times
                </a>
            <% } else { %>
                <a href="<%= ctx %>/doctors">Back to doctors</a>
            <% } %>
        </div>
    <% } %>

    <% if (hasDetails) { %>

        <div class="grid">

            <!-- Appointment details -->
            <section class="panel" aria-labelledby="visit-h">

                <h2 id="visit-h">Your visit</h2>

                <div class="when">
                    <span><%= a(request, "slotDate") %></span>
                    <span class="picked"><%= a(request, "slotTime") %></span>
                </div>

                <dl class="facts">

                    <div>
                        <dt>Doctor</dt>
                        <dd><%= doctorName %></dd>
                    </div>

                    <div>
                        <dt>Specialty</dt>
                        <dd><%= a(request, "specialty") %></dd>
                    </div>

                    <div>
                        <dt>Room</dt>
                        <dd><%= a(request, "room") %></dd>
                    </div>

                </dl>
            </section>

            <!-- Payment details -->
            <section class="panel" aria-labelledby="pay-h">

                <h2 id="pay-h">What you'll pay</h2>

                <% if (hasQuote) { %>

                    <dl class="facts">

                        <div>
                            <dt>Consultation fee</dt>
                            <dd><%= a(request, "q_fee") %> EGP</dd>
                        </div>

                        <% if (!discount.isEmpty() && !"0.00".equals(discount)) { %>
                            <div>
                                <dt>Loyalty discount</dt>
                                <dd>−<%= discount %> EGP</dd>
                            </div>
                        <% } %>

                        <% if (!plan.isEmpty()) { %>
                            <div>
                                <dt>Insurance (<%= plan %>)</dt>
                                <dd>−<%= a(request, "q_covered") %> EGP</dd>
                            </div>
                        <% } %>

                        <div>
                            <dt>Booking fee</dt>
                            <dd><%= a(request, "q_booking") %> EGP</dd>
                        </div>

                        <div class="total">
                            <dt>Total</dt>
                            <dd><%= a(request, "q_total") %> EGP</dd>
                        </div>

                    </dl>

                    <p class="note">
                        The booking fee is never covered by insurance.
                    </p>

                <% } else { %>

                    <p class="note">
                        We can't show the price right now.
                        You'll see the total on your confirmation.
                    </p>

                <% } %>

            </section>

        </div>

        <!-- Booking form -->
        <section class="panel" style="margin-top:1.25rem"
                 aria-labelledby="reason-h">

            <h2 id="reason-h">Reason for the visit</h2>

            <form action="<%= ctx %>/book" method="post">

                <input type="hidden"
                       name="doctor_id"
                       value="<%= a(request, "doctor_id") %>">

                <input type="hidden"
                       name="slot_id"
                       value="<%= a(request, "slot_id") %>">

                <div class="field">

                    <label for="reason">
                        What should the doctor know?
                    </label>

                    <textarea
                        id="reason"
                        name="reason"
                        maxlength="255"
                        required
                        aria-describedby="reason-hint"><%= a(request, "form_reason") %></textarea>

                    <span class="hint" id="reason-hint">
                        A short note is enough. Up to 255 characters.
                    </span>

                </div>

                <button class="btn"
                        type="submit"
                        <%= canBook ? "" : "disabled" %>>
                    Confirm booking
                </button>

            </form>

        </section>

    <% } else { %>

        <!-- No appointment details were supplied by the previous page. -->
        <section class="panel">

            <h2>Appointment details unavailable</h2>

            <p>
                We couldn't retrieve the selected doctor or appointment slot.
                Please return to the doctors list and select an appointment again.
            </p>

            <a class="btn" href="<%= ctx %>/doctors">
                Browse doctors
            </a>

        </section>

    <% } %>

</main>

</body>
</html>
