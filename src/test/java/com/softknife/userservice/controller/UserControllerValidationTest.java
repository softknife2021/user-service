package com.softknife.userservice.controller;

import com.softknife.userservice.model.User;
import com.softknife.userservice.service.UserService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

/**
 * Regression for release#230 — empty POST /api/users used to return 201.
 * Now it must return 400 with a fieldErrors array.
 */
@WebMvcTest(UserController.class)
@Import(ValidationExceptionHandler.class)
class UserControllerValidationTest {

    @Autowired private MockMvc mvc;
    @MockBean private UserService userService;

    @Test
    @WithMockUser
    void emptyBodyReturns400WithFieldErrors() throws Exception {
        mvc.perform(post("/api/users")
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.error").value("VALIDATION_FAILED"))
                .andExpect(jsonPath("$.fieldErrors").isArray());
    }

    @Test
    @WithMockUser
    void blankUsernameReturns400() throws Exception {
        String body = "{\"username\":\"\",\"email\":\"a@b.com\",\"password\":\"secret123\"}";
        mvc.perform(post("/api/users")
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.fieldErrors[?(@.field == 'username')]").exists());
    }

    @Test
    @WithMockUser
    void badEmailReturns400() throws Exception {
        String body = "{\"username\":\"alice\",\"email\":\"not-an-email\",\"password\":\"secret123\"}";
        mvc.perform(post("/api/users")
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.fieldErrors[?(@.field == 'email')]").exists());
    }

    // release-repo #277 — arbitrary role strings must be rejected (priv-esc vector).
    @Test
    @WithMockUser
    void arbitraryRoleReturns400() throws Exception {
        String body = "{\"username\":\"alice\",\"email\":\"a@b.com\",\"password\":\"secret123\",\"role\":\"SUPERADMIN_HACKER\"}";
        mvc.perform(post("/api/users")
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.fieldErrors[?(@.field == 'role')]").exists());
    }

    @Test
    @WithMockUser
    void allowedRolePasses() throws Exception {
        when(userService.create(any(User.class))).thenReturn(
                User.builder().id(9L).username("alice").email("a@b.com").role("ADMIN").active(true).build());
        String body = "{\"username\":\"alice\",\"email\":\"a@b.com\",\"password\":\"secret123\",\"role\":\"ADMIN\"}";
        mvc.perform(post("/api/users")
                        .with(csrf())
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.role").value("ADMIN"));
    }
}
