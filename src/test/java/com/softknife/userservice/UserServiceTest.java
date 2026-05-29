package com.softknife.userservice;

import com.softknife.userservice.model.User;
import com.softknife.userservice.service.UserService;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class UserServiceTest {
    private final UserService service = new UserService();

    @Test
    void testFindAll() {
        assertEquals(3, service.findAll().size());
    }

    @Test
    void testCreateUser() {
        User user = User.builder().username("test").email("t@t.com").password("p").role("USER").build();
        User created = service.create(user);
        assertNotNull(created.getId());
        assertEquals("test", created.getUsername());
    }

    @Test
    void testFindByUsername() {
        assertTrue(service.findByUsername("admin").isPresent());
        assertFalse(service.findByUsername("nonexistent").isPresent());
    }

    @Test
    void testDeleteUser() {
        User user = User.builder().username("del").email("d@d.com").password("p").role("USER").build();
        User created = service.create(user);
        assertTrue(service.delete(created.getId()));
        assertFalse(service.findById(created.getId()).isPresent());
    }

    // release-repo #265 / user-service#2 — a PUT that omits `active` must NOT
    // deactivate the user. `active` omitted → null → preserved.
    @Test
    void updateOmittingActive_preservesActive() {
        // user id 2 (john.doe) seeds active=true
        assertEquals(Boolean.TRUE, service.findById(2L).orElseThrow().getActive());

        User patch = User.builder()
                .username("john.doe").email("john.doe@example.com")
                .password("password123").role("USER")
                .build();                       // active left null (omitted)

        User updated = service.update(2L, patch).orElseThrow();
        assertEquals(Boolean.TRUE, updated.getActive(),
                "omitting `active` on update must not reset it to false");
    }

    @Test
    void updateWithExplicitActiveFalse_deactivates() {
        User patch = User.builder()
                .username("john.doe").email("john.doe@example.com")
                .password("password123").role("USER")
                .active(false)                  // explicit
                .build();
        User updated = service.update(2L, patch).orElseThrow();
        assertEquals(Boolean.FALSE, updated.getActive(),
                "an explicit active=false must still apply");
    }

    @Test
    void updateOmittingRole_preservesRole() {
        String before = service.findById(2L).orElseThrow().getRole();
        User patch = User.builder()
                .username("john.doe").email("new@example.com").password("password123")
                .build();                       // role omitted
        User updated = service.update(2L, patch).orElseThrow();
        assertEquals(before, updated.getRole(), "omitting `role` must not change it");
        assertEquals("new@example.com", updated.getEmail());
    }
}
