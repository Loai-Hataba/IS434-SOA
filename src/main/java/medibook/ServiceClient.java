package medibook;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class ServiceClient {
    public static final String UNAVAILABLE = "This service is temporarily unavailable, please try again.";

    // Book, cancel and quote make several calls between services, so the reply can
    // legitimately take longer than the 3 s that a single Flask call is allowed.
    private static final Duration SLOW_TIMEOUT = Duration.ofSeconds(15);

    private static final ObjectMapper JSON = new ObjectMapper();
    private static final HttpClient HTTP = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

    private ServiceClient() {
    }

    public static ApiResult get(String url) throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .timeout(Duration.ofSeconds(3))
                .GET()
                .build();
        return send(request);
    }

    public static ApiResult put(String url) throws IOException, InterruptedException {
        return send(HttpRequest.newBuilder(URI.create(url))
                .timeout(SLOW_TIMEOUT)
                .PUT(HttpRequest.BodyPublishers.noBody())
                .build());
    }

    public static ApiResult put(String url, Object body) throws IOException, InterruptedException {
        return send(HttpRequest.newBuilder(URI.create(url))
                .timeout(SLOW_TIMEOUT)
                .header("Content-Type", "application/json")
                .PUT(HttpRequest.BodyPublishers.ofString(JSON.writeValueAsString(body)))
                .build());
    }

    public static ApiResult post(String url, Object body) throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(url))
                .timeout(SLOW_TIMEOUT)
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(JSON.writeValueAsString(body)))
                .build();
        return send(request);
    }

    public static String errorMessage(ApiResult result, String fallback) {
        String message = result.body().path("error").path("message").asText();
        return message.isBlank() ? fallback : message;
    }

    private static ApiResult send(HttpRequest request) throws IOException, InterruptedException {
        HttpResponse<String> response = HTTP.send(request, HttpResponse.BodyHandlers.ofString());
        JsonNode body = JSON.readTree(response.body());
        if (body == null || body.isMissingNode()) {
            throw new IOException("Service returned a non-JSON response");
        }
        return new ApiResult(response.statusCode(), body);
    }

    public record ApiResult(int statusCode, JsonNode body) {
    }
}
