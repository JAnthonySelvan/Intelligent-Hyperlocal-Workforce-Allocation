import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import ProviderCard from "../components/ProviderCard";
import ProviderDiscoverySection from "../components/ProviderDiscoverySection";
import apiClient from "../services/apiClient";
import {
  fetchMatchingProviders,
  formatServiceRequestApiError,
} from "../services/serviceRequestApi";

vi.mock("../components/ServiceRequestForm", () => ({
  default: function MockServiceRequestForm({ onSubmit, isSubmitting, apiError }) {
    return (
      <div data-testid="mock-service-request-form">
        {apiError && <div role="alert">{apiError}</div>}
        <button
          type="button"
          disabled={isSubmitting}
          onClick={() =>
            onSubmit({
              customer_id: "65f000000000000000000101",
              title: "MCB trips continuously",
              description: "Main MCB keeps tripping whenever the water heater turns on",
              city: "Coimbatore",
              locality: "RS Puram",
              location_zone: "RS Puram",
              longitude: 76.9558,
              latitude: 11.0168,
            })
          }
        >
          Trigger Valid Submit
        </button>
        <button
          type="button"
          disabled={isSubmitting}
          onClick={() =>
            onSubmit({
              customer_id: "65f000000000000000000101",
              title: "Fix my room",
              description: "Need help fixing my room soon",
              city: "Coimbatore",
              locality: "RS Puram",
              location_zone: "RS Puram",
              longitude: 76.9558,
              latitude: 11.0168,
            })
          }
        >
          Trigger Clarification Submit
        </button>
      </div>
    );
  },
}));

const ELECTRICIAN_PROVIDERS = [
  {
    profile_id: "67502b000000000000000201",
    provider_id: "67502a000000000000000102",
    display_name: "Karthik Subramanian",
    primary_category_key: "electrician",
    relevant_skills: ["electrician", "wiring", "mcb_repair"],
    experience_years: 4,
    verification_status: "verified",
    is_available: true,
    active_job_count: 1,
    max_active_jobs: 3,
    remaining_capacity: 2,
    city: "Chennai",
    locality: "Adyar",
    location_zone: "Adyar",
    service_radius_km: 15,
    distance_km: 0.844,
    rating_average: null,
    rating_count: 0,
    completed_jobs_count: 12,
    bio: "Licensed residential electrician for MCB and wiring faults.",
  },
  {
    profile_id: "67502b000000000000000203",
    provider_id: "67502a000000000000000104",
    display_name: "Arun Kumar",
    primary_category_key: "electrician",
    relevant_skills: ["electrician", "appliance_wiring"],
    experience_years: 7,
    verification_status: "verified",
    is_available: true,
    active_job_count: 0,
    max_active_jobs: 2,
    remaining_capacity: 2,
    city: "Chennai",
    locality: "Velachery",
    location_zone: "Velachery",
    service_radius_km: 20,
    distance_km: 4.714,
    rating_average: 4.6,
    rating_count: 8,
    completed_jobs_count: 25,
    bio: null,
  },
];

describe("serviceRequestApi provider discovery helpers", () => {
  it("calls GET /api/v1/service-requests/{id}/providers with expected query params", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValueOnce({
      data: {
        service_request_id: "65f000000000000000000901",
        selected_service_category: "electrician",
        matching_provider_count: 2,
        providers: ELECTRICIAN_PROVIDERS,
      },
    });

    const result = await fetchMatchingProviders(" 65f000000000000000000901 ", {
      maxDistanceKm: 25,
      limit: 10,
    });

    expect(getSpy).toHaveBeenCalledWith(
      "/api/v1/service-requests/65f000000000000000000901/providers",
      { params: { max_distance_km: 25, limit: 10 } }
    );
    expect(result.matching_provider_count).toBe(2);
    expect(result.providers).toHaveLength(2);
  });

  it("rejects empty requestId without making a network request", async () => {
    const getSpy = vi.spyOn(apiClient, "get");
    await expect(fetchMatchingProviders("   ")).rejects.toThrow(
      "A persisted service request ID is required to fetch providers."
    );
    expect(getSpy).not.toHaveBeenCalled();
  });

  it("formats 404, 409, and network errors cleanly", () => {
    expect(formatServiceRequestApiError({ response: { status: 404, data: {} } })).toContain(
      "could not be found"
    );
    expect(formatServiceRequestApiError({ response: { status: 409, data: {} } })).toContain(
      "not currently eligible"
    );
    expect(formatServiceRequestApiError({ request: {} })).toContain(
      "Could not reach the backend API"
    );
  });
});

describe("ProviderCard component", () => {
  it("renders unrated provider stats cleanly and excludes private or booking controls", () => {
    const providerWithIgnoredPrivateFields = {
      ...ELECTRICIAN_PROVIDERS[0],
      phone: "+919999999999",
      email: "karthik@example.invalid",
      coordinates: [76.95, 11.01],
    };

    const { container } = render(<ProviderCard provider={providerWithIgnoredPrivateFields} />);

    expect(screen.getByText("Karthik Subramanian")).toBeInTheDocument();
    expect(screen.getByText("Adyar, Chennai · Adyar")).toBeInTheDocument();
    expect(screen.getByText("Verified")).toBeInTheDocument();
    expect(screen.getByText("Available")).toBeInTheDocument();
    expect(screen.getByText("0.8 km away")).toBeInTheDocument();
    expect(screen.getByText("4 yrs")).toBeInTheDocument();
    expect(screen.getByText("No ratings yet")).toBeInTheDocument();
    expect(screen.getByText("2 slots open · 15 km radius")).toBeInTheDocument();
    expect(screen.getByText("mcb_repair")).toBeInTheDocument();

    expect(container.textContent).not.toContain("+919999999999");
    expect(container.textContent).not.toContain("karthik@example.invalid");
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("renders numeric rating and review count when present", () => {
    render(<ProviderCard provider={ELECTRICIAN_PROVIDERS[1]} />);
    expect(screen.getByText("Arun Kumar")).toBeInTheDocument();
    expect(screen.getByText("4.6 / 5 (8 reviews)")).toBeInTheDocument();
    expect(screen.getByText("4.7 km away")).toBeInTheDocument();
  });
});

describe("ProviderDiscoverySection component", () => {
  it("renders multiple providers, deterministic note, and radius selector changes", () => {
    const onDistanceChange = vi.fn();
    const onRetry = vi.fn();

    render(
      <ProviderDiscoverySection
        requestId="65f000000000000000000901"
        discoveryResult={{
          service_request_id: "65f000000000000000000901",
          selected_service_category: "electrician",
          matching_provider_count: 2,
          providers: ELECTRICIAN_PROVIDERS,
        }}
        isLoading={false}
        error=""
        maxDistanceKm={25}
        onDistanceChange={onDistanceChange}
        onRetry={onRetry}
      />
    );

    expect(screen.getByText("Eligible electrician Providers")).toBeInTheDocument();
    expect(screen.getByText(/ML ranking is not enabled yet/i)).toBeInTheDocument();
    expect(screen.getAllByTestId("provider-card")).toHaveLength(2);

    fireEvent.change(screen.getByLabelText(/Search radius/i), { target: { value: "50" } });
    expect(onDistanceChange).toHaveBeenCalledWith(50);

    fireEvent.click(screen.getByRole("button", { name: "Refresh" }));
    expect(onRetry).toHaveBeenCalledTimes(1);
    expect(screen.queryByRole("button", { name: /book|accept|hire/i })).not.toBeInTheDocument();
  });

  it("renders loading, error with retry, and empty states cleanly", () => {
    const onRetry = vi.fn();
    const { rerender } = render(
      <ProviderDiscoverySection
        requestId="65f000000000000000000901"
        discoveryResult={null}
        isLoading={true}
        error=""
        maxDistanceKm={25}
        onDistanceChange={vi.fn()}
        onRetry={onRetry}
      />
    );

    expect(screen.getByRole("status")).toHaveTextContent("Searching nearby eligible professionals");

    rerender(
      <ProviderDiscoverySection
        requestId="65f000000000000000000901"
        discoveryResult={null}
        isLoading={false}
        error="Database timeout"
        maxDistanceKm={25}
        onDistanceChange={vi.fn()}
        onRetry={onRetry}
      />
    );

    expect(screen.getByRole("alert")).toHaveTextContent("Database timeout");
    fireEvent.click(screen.getByRole("button", { name: "Try Again" }));
    expect(onRetry).toHaveBeenCalledTimes(1);

    rerender(
      <ProviderDiscoverySection
        requestId="65f000000000000000000901"
        discoveryResult={{
          service_request_id: "65f000000000000000000901",
          selected_service_category: "electrician",
          matching_provider_count: 0,
          providers: [],
        }}
        isLoading={false}
        error=""
        maxDistanceKm={10}
        onDistanceChange={vi.fn()}
        onRetry={onRetry}
      />
    );

    expect(screen.getByText("No Eligible Providers Found")).toBeInTheDocument();
  });
});

describe("App customer intake to provider discovery workflow", () => {
  it("fetches matching providers automatically after persisted intake and skips discovery on clarification", async () => {
    const postSpy = vi.spyOn(apiClient, "post");
    const getSpy = vi.spyOn(apiClient, "get").mockImplementation((url) => {
      if (url === "/api/v1/auth/me") {
        return Promise.resolve({
          data: {
            authenticated: true,
            auth_scheme: "httponly_cookie",
            user: {
              id: "67502a000000000000000101",
              role: "customer",
              full_name: "Ananya Krishnan",
              email: "ananya.customer@demo.hyperlocal.invalid",
              account_status: "active",
            },
            provider_profile: null,
            helper_profile: null,
          },
        });
      }
      return Promise.resolve({
        data: {
          service_request_id: "65f000000000000000000901",
          selected_service_category: "electrician",
          matching_provider_count: 2,
          providers: ELECTRICIAN_PROVIDERS,
        },
      });
    });

    postSpy.mockResolvedValueOnce({
      data: {
        persisted: true,
        status: "matched",
        matching_allowed: true,
        selected_service_category: "electrician",
        canonical_category_key: "electrician",
        ml_classification: {
          predicted_category: "Electrician",
          status: "matched",
          confidence: 0.94,
          requires_clarification: false,
          clarification_reason: null,
        },
        requires_clarification: false,
        clarification_reason: null,
        recommended_workflow: "customer_to_provider",
        message: "Service request classified and created successfully.",
        service_request: {
          id: "65f000000000000000000901",
          selected_service_category: "electrician",
          status: "open",
        },
      },
    });

    render(
      <MemoryRouter initialEntries={["/services"]}>
        <AppRoutes />
      </MemoryRouter>
    );
    const submitBtn = await screen.findByRole("button", { name: "Trigger Valid Submit" });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(getSpy).toHaveBeenCalledWith(
        "/api/v1/service-requests/65f000000000000000000901/providers",
        { params: { max_distance_km: 25 } }
      );
    });

    expect(await screen.findByText("Karthik Subramanian")).toBeInTheDocument();
    expect(screen.getByText("Arun Kumar")).toBeInTheDocument();

    postSpy.mockResolvedValueOnce({
      data: {
        persisted: false,
        status: "needs_clarification",
        matching_allowed: false,
        predicted_category: "Painter",
        normalized_category_key: "painter",
        confidence: 0.42,
        requires_clarification: true,
        clarification_reason: "Description is too short or ambiguous.",
        recommended_workflow: null,
        message: "Please clarify your service issue before creating a request.",
        service_request: null,
      },
    });

    fireEvent.click(screen.getByRole("button", { name: "Trigger Clarification Submit" }));

    await waitFor(() => {
      expect(postSpy).toHaveBeenCalledTimes(2);
    });

    const providerCalls = getSpy.mock.calls.filter(([url]) =>
      String(url).includes("/providers")
    );
    expect(providerCalls).toHaveLength(1);
    expect(screen.queryByTestId("provider-card")).not.toBeInTheDocument();
  });
});
