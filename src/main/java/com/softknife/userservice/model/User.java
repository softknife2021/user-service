package com.softknife.userservice.model;

import io.swagger.v3.oas.annotations.media.Schema;
import javax.validation.constraints.Email;
import javax.validation.constraints.NotBlank;
import javax.validation.constraints.Pattern;
import javax.validation.constraints.Size;
import lombok.*;
import java.time.LocalDateTime;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class User {
    private Long id;
    // release-repo #278 — declare the constraints in the OpenAPI spec so API
    // consumers can see them (they existed only as backend validation before).
    @NotBlank(message = "username is required")
    @Size(min = 3, max = 50, message = "username must be 3-50 chars")
    @Schema(description = "Unique username", minLength = 3, maxLength = 50, example = "john.doe")
    private String username;
    @NotBlank(message = "email is required")
    @Email(message = "email must be a valid address")
    @Schema(description = "Valid email address", format = "email", example = "john.doe@example.com")
    private String email;
    @NotBlank(message = "password is required")
    @Size(min = 6, message = "password must be at least 6 chars")
    @Schema(description = "Password (min 6 chars)", minLength = 6)
    private String password;
    // release-repo #277 — reject arbitrary role strings (privilege-escalation
    // vector). @Pattern allows null (create defaults to USER); a non-null role
    // must be one of the allowed values.
    @Pattern(regexp = "USER|ADMIN", message = "role must be one of: USER, ADMIN")
    @Schema(description = "User role", allowableValues = {"USER", "ADMIN"}, example = "USER")
    private String role;
    // release-repo #265 / user-service#2 — Boolean (not primitive boolean) so an
    // omitted `active` on PUT deserializes to null and is distinguishable from an
    // explicit false. update() preserves it when null instead of resetting to
    // false. A primitive boolean defaulted omitted fields to false → silent
    // deactivation on any PUT that didn't resend `active`.
    private Boolean active;
    // user-service expansion — additive contract change for the maintenance measurement.
    @Schema(description = "Contact phone number (E.164)", example = "+1-555-0100")
    private String phone;
    private LocalDateTime createdAt;
    private LocalDateTime updatedAt;
}
