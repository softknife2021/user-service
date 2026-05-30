package com.softknife.userservice.model;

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
    @NotBlank(message = "username is required")
    @Size(min = 3, max = 50, message = "username must be 3-50 chars")
    private String username;
    @NotBlank(message = "email is required")
    @Email(message = "email must be a valid address")
    private String email;
    @NotBlank(message = "password is required")
    @Size(min = 6, message = "password must be at least 6 chars")
    private String password;
    // release-repo #277 — reject arbitrary role strings (privilege-escalation
    // vector). @Pattern allows null (create defaults to USER); a non-null role
    // must be one of the allowed values.
    @Pattern(regexp = "USER|ADMIN", message = "role must be one of: USER, ADMIN")
    private String role;
    // release-repo #265 / user-service#2 — Boolean (not primitive boolean) so an
    // omitted `active` on PUT deserializes to null and is distinguishable from an
    // explicit false. update() preserves it when null instead of resetting to
    // false. A primitive boolean defaulted omitted fields to false → silent
    // deactivation on any PUT that didn't resend `active`.
    private Boolean active;
    private LocalDateTime createdAt;
    private LocalDateTime updatedAt;
}
