package medibook;

public final class ServiceConfig {
    public static final String TEAM_NUMBER = "16";
    public static final String APPOINTMENT_SERVICE_URL = url("APPOINTMENT_SERVICE_URL", "http://localhost:5001");
    public static final String DOCTOR_SERVICE_URL = url("DOCTOR_SERVICE_URL", "http://localhost:5002");
    public static final String BILLING_SERVICE_URL = url("BILLING_SERVICE_URL", "http://localhost:5003");
    public static final String PATIENT_SERVICE_URL = url("PATIENT_SERVICE_URL", "http://localhost:5004");

    private ServiceConfig() {
    }

    private static String url(String key, String fallback) {
        String value = System.getenv(key);
        if (value == null || value.isBlank()) {
            return fallback;
        }
        return value.endsWith("/") ? value.substring(0, value.length() - 1) : value;
    }
}
