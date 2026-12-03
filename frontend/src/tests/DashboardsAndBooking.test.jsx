import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import apiClient from "../services/apiClient";

const CUSTOMER_SESSION = {
  authenticated: true,
  auth_scheme: "httponly_cookie",
  user: {
    id: "67502a000000000000000101",
    role: "customer",
    full_name: "Ananya Krishnan",
    email: "ananya@example.com",
    phone: "+919876500101",
    account_status: "active",
  },
  provider_profile: null,
  helper_profile: null,
};

const PROVIDER_SESSION = {
  authenticated: true,
  auth_scheme: "httponly_cookie",
  user: {
    id: "67502a000000000000000201",
    role: "provider",
    full_name: "Karthik Subramanian",
    email: "karthik@example.com",
    phone: "+919876500201",
    account_status: "active",
  },
  provider_profile: {
    id: "67502b000000000000000301",
    primary_category_key: "electrician",
    verification_status: "verified",
  },
  helper_profile: null,
};

describe("Role Dashboards, C2P Booking Flow & Honest Pending States", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders CustomerDashboardPage from real APIs, selects a provider to create a booking, and submits a completed-booking review", async () => {
    const requestItem = {
      id: "67502e000000000000000501",
      request_text: "Main MCB trips repeatedly when AC turns on",
      selected_service_category: "electrician",
      urgency: "high",
      expected_duration_hours: 2,
      status: "open",
      address: { city: "Chennai", locality: "Adyar" },
    };

    const completedBookingItem = {
      booking: {
        id: "67502f000000000000000601",
        booking_code: "BK-C2P-1001",
        workflow_type: "customer_to_provider",
        service_request_id: requestItem.id,
        requester_id: CUSTOMER_SESSION.user.id,
        worker_id: "67502a000000000000000201",
        worker_profile_id: "67502b000000000000000301",
        canonical_category_key: "electrician",
        status: "completed",
        scheduled_start: "2026-12-05T10:00:00Z",
        expected_duration_hours: 2,
        reviewed_by_requester: false,
        service_location: {
          city: "Chennai",
          locality: "Adyar",
          location_zone: "Adyar",
          address_unlocked: true,
        },
      },
      request_text: "Main MCB trips repeatedly when AC turns on",
      selected_service_category: "electrician",
      requester_name: "Ananya Krishnan",
      worker_name: "Karthik Subramanian",
      street_line: "42 Gandhi Nagar Main Rd",
      postal_code: "600020",
    };

    vi.spyOn(apiClient, "get").mockImplementation((url) => {
      if (url === "/api/v1/auth/me") return Promise.resolve({ data: CUSTOMER_SESSION });
      if (url === "/api/v1/customers/me/summary") {
        return Promise.resolve({
          data: {
            total_requests: 1,
            pending_requests: 1,
            active_bookings: 0,
            completed_services: 1,
          },
        });
      }
      if (url === "/api/v1/customers/me/requests") {
        return Promise.resolve({ data: [requestItem] });
      }
      if (url === "/api/v1/bookings") {
        return Promise.resolve({ data: [completedBookingItem] });
      }
      if (url === "/api/v1/service-categories") {
        return Promise.resolve({
          data: {
            total_count: 1,
            categories: [
              {
                id: "cat1",
                canonical_key: "electrician",
                display_name: "Electrician",
                worker_type: "service_provider",
                description: "Electrical inspection and repairs",
                supported_workflows: ["customer_to_provider"],
                is_active: true,
              },
            ],
          },
        });
      }
      if (url === `/api/v1/service-requests/${requestItem.id}/providers`) {
        return Promise.resolve({
          data: {
            service_request_id: requestItem.id,
            service_category: "electrician",
            ranking_mode: "deterministic_distance_verified_workload",
            total_matches: 1,
            providers: [
              {
                profile_id: "67502b000000000000000301",
                provider_id: "67502a000000000000000201",
                display_name: "Karthik Subramanian",
                primary_category_key: "electrician",
                relevant_skills: ["mcb_repair"],
                experience_years: 4,
                city: "Chennai",
                locality: "Adyar",
                location_zone: "Adyar",
                distance_km: 1.2,
                verification_status: "verified",
                is_available: true,
                current_workload: 0,
                max_active_workload: 3,
                remaining_capacity: 3,
                service_radius_km: 15,
                rating_average: null,
                rating_count: 0,
              },
            ],
          },
        });
      }
      if (url === "/api/v1/notifications") return Promise.resolve({ data: [] });
      if (url === "/api/v1/reviews/me") return Promise.resolve({ data: [] });
      return Promise.resolve({ data: {} });
    });

    const postSpy = vi.spyOn(apiClient, "post").mockImplementation((url) => {
      if (url === "/api/v1/bookings") {
        return Promise.resolve({
          data: {
            id: "67502f000000000000000602",
            booking_code: "BK-C2P-NEW2",
            status: "pending_acceptance",
          },
        });
      }
      if (url === "/api/v1/reviews") {
        return Promise.resolve({
          data: {
            id: "675029000000000000000701",
            rating: 5,
            comment: "Clean MCB replacement",
          },
        });
      }
      return Promise.resolve({ data: {} });
    });

    render(
      <MemoryRouter initialEntries={["/customer/dashboard"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(
      await screen.findByRole("heading", { name: "Welcome, Ananya Krishnan" })
    ).toBeInTheDocument();
    expect(await screen.findByText("Popular Service Categories")).toBeInTheDocument();

    // Switch to My Requests and load matching providers + select provider
    fireEvent.click(screen.getByRole("button", { name: "My Requests" }));
    expect(await screen.findByText(/Main MCB trips repeatedly when AC turns on/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Discover Nearby Providers/i }));
    expect(await screen.findByText("Karthik Subramanian")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Select Provider" }));
    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith("/api/v1/bookings", {
        service_request_id: requestItem.id,
        worker_id: "67502a000000000000000201",
        worker_profile_id: "67502b000000000000000301",
        idempotency_key: `c2p-${requestItem.id}-67502a000000000000000201`,
      });
    });
    expect(await screen.findByText(/Booking BK-C2P-NEW2 created cleanly/i)).toBeInTheDocument();

    // Submit a review for completed booking inside My Bookings
    fireEvent.click(await screen.findByRole("button", { name: "Leave Verified Review" }));
    fireEvent.change(screen.getByLabelText("Review Comment (Optional)"), {
      target: { value: "Clean MCB replacement" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Submit Verified Review" }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith("/api/v1/reviews", {
        booking_id: completedBookingItem.booking.id,
        rating: 5,
        comment: "Clean MCB replacement",
        tags: [],
      });
    });
  });

  it("renders ProviderDashboardPage with masked pre-acceptance address, booking accept action, and availability toggle", async () => {
    const incomingBooking = {
      booking: {
        id: "67502f000000000000000609",
        booking_code: "BK-C2P-9001",
        workflow_type: "customer_to_provider",
        service_request_id: "67502e000000000000000509",
        requester_id: "67502a000000000000000101",
        worker_id: PROVIDER_SESSION.user.id,
        worker_profile_id: "67502b000000000000000301",
        canonical_category_key: "electrician",
        status: "pending_acceptance",
        scheduled_start: "2026-12-06T09:00:00Z",
        expected_duration_hours: 1.5,
        reviewed_by_requester: false,
        service_location: {
          city: "Chennai",
          locality: "Adyar",
          location_zone: "Adyar",
          address_unlocked: false,
        },
      },
      request_text: "Ceiling fan wiring inspection",
      selected_service_category: "electrician",
      requester_name: "Ananya Krishnan",
      worker_name: "Karthik Subramanian",
      street_line: null,
      postal_code: null,
    };

    vi.spyOn(apiClient, "get").mockImplementation((url) => {
      if (url === "/api/v1/auth/me") return Promise.resolve({ data: PROVIDER_SESSION });
      if (url === "/api/v1/providers/me/summary") {
        return Promise.resolve({
          data: {
            incoming_requests_count: 1,
            active_jobs_count: 0,
            completed_jobs_count: 4,
            is_available: true,
            current_workload: 0,
            max_active_workload: 3,
            remaining_capacity: 3,
            rating_average: 4.8,
            rating_count: 6,
            verification_status: "verified",
          },
        });
      }
      if (url === "/api/v1/providers/me/profile") {
        return Promise.resolve({
          data: {
            id: "67502b000000000000000301",
            primary_category_key: "electrician",
            skills: ["mcb_repair", "fan_wiring"],
            bio: "Certified domestic electrician",
            is_available: true,
            current_workload: 0,
            max_active_workload: 3,
            service_radius_km: 15,
            verification_status: "verified",
          },
        });
      }
      if (url === "/api/v1/bookings") return Promise.resolve({ data: [incomingBooking] });
      if (url === "/api/v1/notifications") return Promise.resolve({ data: [] });
      if (url === "/api/v1/service-categories") {
        return Promise.resolve({
          data: {
            total_count: 1,
            categories: [{ canonical_key: "electrician", display_name: "Electrician" }],
          },
        });
      }
      return Promise.resolve({ data: {} });
    });

    const patchSpy = vi.spyOn(apiClient, "patch").mockResolvedValueOnce({
      data: { is_available: false },
    });
    const postSpy = vi.spyOn(apiClient, "post").mockResolvedValueOnce({
      data: { booking_code: "BK-C2P-9001", status: "accepted" },
    });

    render(
      <MemoryRouter initialEntries={["/provider/dashboard"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(
      await screen.findByRole("heading", { name: "Welcome, Karthik Subramanian" })
    ).toBeInTheDocument();
    expect(await screen.findByText("4.8 / 5 (6 reviews)")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Pause Availability" }));
    await waitFor(() => {
      expect(patchSpy).toHaveBeenCalledWith("/api/v1/providers/me/availability", {
        is_available: false,
      });
    });

    fireEvent.click(screen.getByRole("button", { name: /Incoming Requests/i }));
    expect(
      await screen.findByText(/Exact customer street address unlocks automatically once you accept this booking/i)
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Accept Request" }));
    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith(
        `/api/v1/bookings/${incomingBooking.booking.id}/accept`,
        {}
      );
    });
  });

  it("renders live HelperDashboardPage nearby opportunities and apply action", async () => {
    vi.spyOn(apiClient, "get").mockImplementation((url) => {
      if (url === "/api/v1/auth/me") {
        return Promise.resolve({
          data: {
            authenticated: true,
            auth_scheme: "httponly_cookie",
            user: {
              id: "67502a000000000000000901",
              role: "helper",
              full_name: "Suresh Helper",
              email: "suresh@example.com",
              account_status: "active",
            },
            provider_profile: null,
            helper_profile: null,
          },
        });
      }
      if (url === "/api/v1/helpers/me/summary") {
        return Promise.resolve({
          data: {
            nearby_open_opportunities: 1,
            pending_applications_or_invites: 0,
            active_assignments_count: 0,
            completed_assignments_count: 3,
            is_available: true,
            current_workload: 0,
            max_active_workload: 4,
            remaining_capacity: 4,
            verification_status: "verified",
            rating_average: 4.9,
            rating_count: 3,
          },
        });
      }
      if (url === "/api/v1/helpers/me/profile") {
        return Promise.resolve({
          data: {
            id: "67502c000000000000000801",
            skills: ["Loading and Unloading", "General Labour"],
            experience_years: 2,
            city: "Chennai",
            locality: "Velachery",
            location_zone: "Urban",
            service_radius_km: 15,
            is_available: true,
            current_workload: 0,
            max_active_workload: 4,
            completed_jobs_count: 3,
            verification_status: "verified",
            rating_average: 4.9,
            rating_count: 3,
          },
        });
      }
      if (url === "/api/v1/helper-requirements/nearby") {
        return Promise.resolve({
          data: [
            {
              id: "67502e000000000000000777",
              workflow_type: "customer_to_helper",
              requester_id: "67502a000000000000000101",
              requester_role: "customer",
              title: "Shift apartment sofa to second floor",
              description: "Need reliable lifting support for heavy furniture.",
              required_skill_key: "loading_and_unloading",
              required_skill_label: "Loading and Unloading",
              additional_skill_keys: [],
              number_of_workers: 1,
              filled_workers_count: 0,
              task_complexity: "Medium",
              expected_duration_hours: 2,
              urgency: "Normal",
              material_required: false,
              city: "Chennai",
              locality: "Adyar",
              location_zone: "Urban",
              status: "open",
              distance_km: 2.3,
            },
          ],
        });
      }
      if (["/api/v1/helper-applications/mine", "/api/v1/bookings", "/api/v1/notifications"].includes(url)) {
        return Promise.resolve({ data: [] });
      }
      return Promise.resolve({ data: {} });
    });

    const postSpy = vi.spyOn(apiClient, "post").mockResolvedValueOnce({
      data: { id: "app1", status: "pending", requirement_id: "67502e000000000000000777" },
    });

    render(
      <MemoryRouter initialEntries={["/helper/dashboard"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(await screen.findByRole("heading", { name: "Welcome, Suresh Helper" })).toBeInTheDocument();
    expect(await screen.findByText("4.9 / 5 (3 reviews)")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Nearby Requirements/i }));
    expect(await screen.findByText("Shift apartment sofa to second floor")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Apply to Requirement" }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledWith(
        "/api/v1/helper-requirements/67502e000000000000000777/apply",
        { cover_note: "Available and ready to assist on schedule." }
      );
    });
  });

  it("renders live AdminDashboardPage overview counts and worker verification approval", async () => {
    vi.spyOn(apiClient, "get").mockImplementation((url) => {
      if (url === "/api/v1/auth/me") {
        return Promise.resolve({
          data: {
            authenticated: true,
            auth_scheme: "httponly_cookie",
            user: {
              id: "67502a000000000000000999",
              role: "admin",
              full_name: "Platform Admin",
              email: "admin@example.com",
              account_status: "active",
            },
            provider_profile: null,
            helper_profile: null,
          },
        });
      }
      if (url === "/api/v1/admin/overview") {
        return Promise.resolve({
          data: {
            total_users: 6,
            total_customers: 2,
            total_providers: 2,
            total_helpers: 1,
            pending_provider_verifications: 1,
            verified_providers: 1,
            pending_helper_verifications: 0,
            verified_helpers: 1,
            open_service_requests: 2,
            total_bookings: 1,
            active_bookings: 0,
            completed_bookings: 1,
            open_helper_requirements: 0,
            total_helper_applications: 0,
            visible_reviews_count: 1,
          },
        });
      }
      if (url === "/api/v1/admin/workers") {
        return Promise.resolve({
          data: [
            {
              profile_id: "67502b000000000000000555",
              user_id: "67502a000000000000000555",
              worker_role: "provider",
              full_name: "New Pending Electrician",
              email: "pending@example.com",
              account_status: "active",
              verification_status: "pending",
              is_available: true,
              city: "Chennai",
              locality: "Adyar",
              primary_category_or_skills: ["electrician"],
              experience_years: 3,
              current_workload: 0,
              max_active_workload: 3,
              completed_jobs_count: 0,
            },
          ],
        });
      }
      if (url === "/api/v1/admin/users") return Promise.resolve({ data: [] });
      if (url === "/api/v1/service-categories") return Promise.resolve({ data: { categories: [] } });
      return Promise.resolve({ data: {} });
    });

    const patchSpy = vi.spyOn(apiClient, "patch").mockResolvedValueOnce({
      data: {
        profile_id: "67502b000000000000000555",
        worker_role: "provider",
        full_name: "New Pending Electrician",
        verification_status: "verified",
      },
    });

    render(
      <MemoryRouter initialEntries={["/admin/dashboard"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(await screen.findByText("Admin Operational Summary")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Verify Workers/i }));
    expect(await screen.findByText("New Pending Electrician")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Approve Verification" }));
    await waitFor(() => {
      expect(patchSpy).toHaveBeenCalledWith(
        "/api/v1/admin/providers/67502b000000000000000555/verify",
        {
          verification_status: "verified",
          reason: "Updated to verified by Admin Console",
        }
      );
    });
  });
});
