package com.softknife.userservice.controller;

import com.softknife.userservice.service.ErrorSimulatorService;
import com.softknife.userservice.service.UserService;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

/**
 * Error simulation endpoints for testing the Code-Test-Log Triangle.
 * Each endpoint calls a service method that produces real exceptions
 * with stack traces pointing to specific Java classes and line numbers.
 */
@RestController
@RequestMapping("/api/test/errors")
@RequiredArgsConstructor
@Slf4j
public class ErrorSimulatorController {

    private final ErrorSimulatorService errorService;
    private final UserService userService;

    @GetMapping("/null-pointer")
    public ResponseEntity<?> nullPointer() {
        String result = errorService.processNullValue();
        return ResponseEntity.ok(Map.of("result", result));
    }

    @GetMapping("/stack-overflow")
    public ResponseEntity<?> stackoverflow() {
        int result = errorService.computeRecursive(0);
        return ResponseEntity.ok(Map.of("result", result));
    }

    @GetMapping("/out-of-memory")
    public ResponseEntity<?> outOfMemory() {
        errorService.simulateMemoryPressure();
        return ResponseEntity.ok(Map.of("status", "memory_pressure_logged"));
    }

    @GetMapping("/slow-query")
    public ResponseEntity<?> slowQuery() {
        errorService.simulateSlowQuery();
        return ResponseEntity.ok(Map.of("status", "slow_query_logged"));
    }

    /**
     * Real, tunable latency for load testing. Defaults give a ~50ms median with a
     * 10% chance of a +450ms tail — so p50 looks healthy while p95/p99 blow an SLO.
     * Query params: ms (base), jitter, tailPct (0-100), tailMs.
     * Examples: /latency (default) · /latency?ms=200 · /latency?ms=20&tailPct=25&tailMs=800
     */
    @GetMapping("/latency")
    public ResponseEntity<?> latency(
            @RequestParam(name = "ms", defaultValue = "50") long ms,
            @RequestParam(name = "jitter", defaultValue = "20") long jitter,
            @RequestParam(name = "tailPct", defaultValue = "10") int tailPct,
            @RequestParam(name = "tailMs", defaultValue = "450") long tailMs) {
        long served = errorService.simulateLatency(ms, jitter, tailPct, tailMs);
        return ResponseEntity.ok(Map.of("status", "ok", "servedMs", served));
    }

    @GetMapping("/connection-pool")
    public ResponseEntity<?> connectionPool() {
        errorService.simulateConnectionExhaustion();
        return ResponseEntity.status(503).body(Map.of(
                "error", "SERVICE_UNAVAILABLE",
                "message", "Connection pool exhausted"));
    }

    @GetMapping("/security")
    public ResponseEntity<?> securityWarning() {
        errorService.simulateSecurityIssue();
        return ResponseEntity.status(401).body(Map.of(
                "error", "UNAUTHORIZED",
                "message", "Security validation failed"));
    }

    @GetMapping("/deadlock")
    public ResponseEntity<?> deadlock() {
        errorService.simulateDeadlock();
        return ResponseEntity.status(500).body(Map.of(
                "error", "DEADLOCK",
                "message", "Database deadlock detected"));
    }

    @GetMapping("/deprecation")
    public ResponseEntity<?> deprecation() {
        errorService.simulateDeprecation();
        return ResponseEntity.ok(Map.of("status", "deprecation_logged"));
    }

    @GetMapping("/mixed")
    public ResponseEntity<?> mixedErrors() {
        String result = errorService.processWithMultipleErrors();
        return ResponseEntity.ok(Map.of("result", result));
    }

    @PostMapping("/reset")
    public ResponseEntity<?> resetData() {
        userService.reset();
        log.info("User data reset to seed state");
        return ResponseEntity.ok(Map.of("status", "reset", "message", "User data reset to 3 seed users"));
    }

    /**
     * Auto-cleanup every hour — reset data to prevent accumulation from tests.
     */
    @org.springframework.scheduling.annotation.Scheduled(fixedRate = 3600000)
    public void scheduledReset() {
        userService.reset();
        log.info("Scheduled hourly data reset completed");
    }
}
