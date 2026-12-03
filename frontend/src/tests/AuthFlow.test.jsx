import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import apiClient from "../services/apiClient";

function mockDefaultGetResponses(authResponse) {
  return vi.spyOn(apiClient, "get").mockImplementation((url) => {
    if (url === "/api/v1/auth/me") {
      return authResponse;
    }
    if (url === "/api/v1/customers/me/summary") {
      return Promise.resolve({
        data: {
          total_requests: 0,
          pending_requests: 0,
          active_bookings: 0,
          completed_services: 0,
        },
      });
    }
    if (url === "/api/v1/providers/me/summary") {
      return Promise.resolve({
        data: {
          incoming_requests_count: 0,
          active_jobs_count: 0,
          completed_jobs_count: 0,
          is_available: true,
          current_workload: 0,
          max_active_workload: 3,
          remaining_capacity: 3,
          rating_average: null,
          rating_count: 0,
          verification_status: "pending",
        },
      });
    }
    if (url === "/api/v1/providers/me/profile") {
      return Promise.resolve({
        data: {
          id: "67502b000000000000000301",
          primary_category_key: "electrician",
          skills: ["MCB Wiring"],
          is_available: true,
          current_workload: 0,
          max_active_workload: 3,
          service_radius_km: 15,
          verification_status: "pending",
        },
      });
    }
    if (url === "/api/v1/service-categories") {
      return Promise.resolve({
        data: {
          total_count: 1,
          categories: [
            {
              id: "67502d000000000000000401",
              canonical_key: "electrician",
              display_name: "Electrician",
              worker_type: "service_provider",
              description: "Electrical work",
              supported_workflows: ["customer_to_provider"],
              is_active: true,
            },
          ],
        },
      });
    }
    if (
      [
        "/api/v1/customers/me/requests",
        "/api/v1/bookings",
        "/api/v1/notifications",
        "/api/v1/reviews/me",
      ].includes(url)
    ) {
      return Promise.resolve({ data: [] });
    }
    return Promise.resolve({ data: {} });
  });
}

describe("Frontend Authentication, Role Selection & Route Guards", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("logs in a customer, toggles password visibility, and navigates to /customer/dashboard", async () => {
    mockDefaultGetResponses(Promise.reject({ response: { status: 401, data: {} } }));
    const postSpy = vi.spyOn(apiClient, "post").mockResolvedValueOnce({
      data: {
        authenticated: true,
        auth_scheme: "httponly_cookie",
        user: {
          id: "67502a000000000000000101",
          role: "customer",
          full_name: "Ananya Krishnan",
          email: "ananya@example.com",
          account_status: "active",
        },
        provider_profile: null,
        helper_profile: null,
      },
    });

    render(
      <MemoryRouter initialEntries={["/login"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    const passwordInput = await screen.findByLabelText("Password");
    expect(passwordInput).toHaveAttribute("type", "password");
    fireEvent.click(screen.getByRole("button", { name: "Show password" }));
    expect(passwordInput).toHaveAttribute("type", "text");

    fireEvent.change(screen.getByLabelText(/Email Address/i), {
      target: { value: "ananya@example.com" },
    });
    fireEvent.change(passwordInput, { target: { value: "StrongPass123" } });
    fireEvent.click(screen.getByRole("button", { name: "Sign In" }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith("/api/v1/auth/login", {
        email: "ananya@example.com",
        password: "StrongPass123",
      });
    });

    expect(
      await screen.findByRole("heading", { name: "Welcome, Ananya Krishnan" })
    ).toBeInTheDocument();
  });

  it("blocks unauthenticated dashboard access and prevents wrong-role dashboard access", async () => {
    mockDefaultGetResponses(Promise.reject({ response: { status: 401, data: {} } }));

    render(
      <MemoryRouter initialEntries={["/customer/dashboard"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(
      await screen.findByRole("heading", { name: "Sign In to Hyperlocal Workforce" })
    ).toBeInTheDocument();

    // Authenticated as customer attempting to open /provider/dashboard -> blocked
    mockDefaultGetResponses(
      Promise.resolve({
        data: {
          authenticated: true,
          auth_scheme: "httponly_cookie",
          user: {
            id: "67502a000000000000000101",
            role: "customer",
            full_name: "Ananya Krishnan",
            email: "ananya@example.com",
            account_status: "active",
          },
          provider_profile: null,
          helper_profile: null,
        },
      })
    );

    render(
      <MemoryRouter initialEntries={["/provider/dashboard"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(await screen.findByText("Role Access Restricted")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Go to Your Dashboard" })).toHaveAttribute(
      "href",
      "/customer/dashboard"
    );
  });

  it("registers a Service Provider cleanly using catalog categories and excludes admin role", async () => {
    mockDefaultGetResponses(Promise.reject({ response: { status: 401, data: {} } }));

    const postSpy = vi.spyOn(apiClient, "post").mockResolvedValueOnce({
      data: {
        authenticated: true,
        auth_scheme: "httponly_cookie",
        user: {
          id: "67502a000000000000000201",
          role: "provider",
          full_name: "Karthik Electricals",
          email: "karthik@example.com",
          account_status: "active",
        },
        provider_profile: {
          id: "67502b000000000000000301",
          primary_category_key: "electrician",
          verification_status: "pending",
        },
        helper_profile: null,
      },
    });

    render(
      <MemoryRouter initialEntries={["/register"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(screen.queryByRole("button", { name: /admin/i })).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Service Provider/i }));

    expect(await screen.findByLabelText(/Primary Category/i)).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText(/Full Name/i), {
      target: { value: "Karthik Electricals" },
    });
    fireEvent.change(screen.getByLabelText(/Email Address/i), {
      target: { value: "karthik@example.com" },
    });
    fireEvent.change(screen.getByLabelText(/^Password/i), {
      target: { value: "StrongPass99" },
    });
    fireEvent.change(screen.getByLabelText(/Primary Category/i), {
      target: { value: "electrician" },
    });
    fireEvent.change(screen.getByLabelText(/Skills \(comma-separated\)/i), {
      target: { value: "MCB Wiring, Fan Repair" },
    });
    fireEvent.change(screen.getByLabelText(/Experience \(years\)/i), {
      target: { value: "4" },
    });
    fireEvent.change(screen.getByLabelText(/^City/i), {
      target: { value: "Chennai" },
    });
    fireEvent.change(screen.getByLabelText(/^Latitude/i), {
      target: { value: "13.0067" },
    });
    fireEvent.change(screen.getByLabelText(/^Longitude/i), {
      target: { value: "80.2565" },
    });

    fireEvent.click(screen.getByRole("button", { name: "Create Account" }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith(
        "/api/v1/auth/register",
        expect.objectContaining({
          role: "provider",
          email: "karthik@example.com",
          provider_profile: expect.objectContaining({
            primary_category_key: "electrician",
            skills: ["MCB Wiring", "Fan Repair"],
          }),
        })
      );
    });

    expect(
      await screen.findByRole("heading", { name: "Welcome, Karthik Electricals" })
    ).toBeInTheDocument();
  });
});
