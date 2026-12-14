
<%@ page contentType="text/html;charset=UTF-8" language="java" %>
<%@ page import="medibook.PatientApi" %>
<%@ page import="com.fasterxml.jackson.databind.JsonNode" %>
<%@ page import="com.fasterxml.jackson.databind.ObjectMapper" %>
<%@ page import="java.math.BigDecimal,java.math.RoundingMode" %>

<%!
    private static String getValue(JsonNode node, String key) {
        if (node == null || node.isNull()) return "";
        JsonNode value = node.get(key);
        if (value == null || value.isNull()) return "";
        return value.asText("");
    }

    private static String safeValue(JsonNode node, String key) {
        return PatientApi.escapeHtml(getValue(node, key));
    }

    private static String moneyValue(JsonNode node, String key) {
        String raw = getValue(node, key);

        if (raw.isEmpty()) return "0.00";

        try {
            return new BigDecimal(raw)
                .setScale(2, RoundingMode.HALF_UP)
                .toPlainString();
        } catch (Exception e) {
            return PatientApi.escapeHtml(raw);
        }
    }
%>

<%
    // Require a logged-in patient.
    if (session.getAttribute("patientId") == null) {
        response.sendRedirect(request.getContextPath() + "/login.jsp");
        return;
    }

    String ctx = request.getContextPath();

    // Retrieve the booking response saved by the future booking servlet.
    String raw = (String) session.getAttribute("lastBooking");

    if (raw == null || raw.trim().isEmpty()) {
        response.sendRedirect(ctx + "/doctors");
        return;
    }

    JsonNode booking = null;
    boolean invalidBooking = false;

    try {
        ObjectMapper mapper = new ObjectMapper();
        booking = mapper.readTree(raw);

        if (booking == null || !booking.isObject()) {
            invalidBooking = true;
        }
    } catch (Exception e) {
        invalidBooking = true;
    }

    JsonNode doctor = booking == null ? null : booking.get("doctor");
    JsonNode slot = booking == null ? null : booking.get("slot");
    JsonNode invoice = booking == null ? null : booking.get("invoice");

    String appointmentId = safeValue(booking, "appointment_id");
    String status = safeValue(booking, "status");

    String doctorName = safeValue(doctor, "name");
    String doctorRoom = safeValue(doctor, "room");

    String slotDate = safeValue(slot, "slot_date");
    String startTime = safeValue(slot, "start_time");

    boolean notificationSent =
        "SENT".equals(getValue(booking, "notification"));

    boolean hasInvoice =
        invoice != null && invoice.isObject();

    boolean hasDoctor =
        doctor != null && doctor.isObject();

    boolean hasSlot =
        slot != null && slot.isObject();
%>

<!DOCTYPE html>
<html lang="en">

<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">

    <title>Appointment confirmed – MediBook-16</title>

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

    <% if (invalidBooking) { %>

        <h1>Booking information unavailable</h1>

        <div class="alert error" role="alert">
            We couldn't read your appointment confirmation.
            Please contact the clinic before attempting to book again.
        </div>

    <% } else { %>

        <h1>Appointment confirmed</h1>

        <p class="lead">
            Your appointment number is
            #<%= appointmentId.isEmpty() ? "Pending" : appointmentId %>.
        </p>

        <% if (notificationSent) { %>

            <div class="alert ok" role="status">
                We sent your confirmation by email and SMS.
            </div>

        <% } else { %>

            <div class="alert error" role="status">
                Your appointment is booked, but we couldn't confirm
                that the email and SMS notifications were sent.
                Keep this page for your details.
            </div>

        <% } %>

        <div class="grid">

            <!-- Appointment details -->
            <section class="panel" aria-labelledby="visit-h">

                <h2 id="visit-h">Your visit</h2>

                <% if (hasSlot) { %>
                    <div class="when">
                        <span><%= slotDate %></span>
                        <span class="picked"><%= startTime %></span>
                    </div>
                <% } %>

                <dl class="facts">

                    <div>
                        <dt>Doctor</dt>
                        <dd>
                            <%= hasDoctor ? doctorName : "Unavailable" %>
                        </dd>
                    </div>

                    <div>
                        <dt>Room</dt>
                        <dd>
                            <%= hasDoctor && !doctorRoom.isEmpty()
                                ? doctorRoom : "Not specified" %>
                        </dd>
                    </div>

                    <div>
                        <dt>Status</dt>
                        <dd>
                            <%= status.isEmpty() ? "Confirmed" : status %>
                        </dd>
                    </div>

                </dl>

            </section>

            <!-- Invoice -->
            <section class="panel" aria-labelledby="pay-h">

                <h2 id="pay-h">Amount due</h2>

                <% if (hasInvoice) { %>

                    <dl class="facts">

                        <div>
                            <dt>Insurance covered</dt>
                            <dd>
                                <%= moneyValue(invoice, "insurance_covered") %> EGP
                            </dd>
                        </div>

                        <div>
                            <dt>Booking fee</dt>
                            <dd>
                                <%= moneyValue(invoice, "booking_fee") %> EGP
                            </dd>
                        </div>

                        <div class="total">
                            <dt>Total</dt>
                            <dd>
                                <%= moneyValue(invoice, "total") %> EGP
                            </dd>
                        </div>

                    </dl>

                <% } else { %>

                    <p class="note">
                        The invoice isn't available yet.
                    </p>

                <% } %>

            </section>

        </div>

    <% } %>

    <div class="actions">
        <a class="btn secondary" href="<%= ctx %>/doctors">
            Back to doctors
        </a>
    </div>

</main>

</body>
</html>
