import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../App";
import apiClient from "../services/apiClient";
import { fetchServiceCategories, formatCategoryApiError } from "../services/serviceCategoryApi";

const LIVE_CATEGORIES = [
  {
    id: "67502d000000000000000401",
    canonical_key: "electrician",
    display_name: "Electrician",
    worker_type: "service_provider",
    description: "Electrical wiring, switches, fans, and MCB faults.",
    supported_workflows: ["customer_to_provider"],
    is_active: true,
  },
  {
    id: "67502d000000000000000402",
    canonical_key: "plumber",
    display_name: "Plumber",
    worker_type: "service_provider",
    description: "Pipelines, taps, sinks, flush tanks, and drainage repair.",
    supported_workflows: ["customer_to_provider"],
    is_active: true,
  },
  {
    id: "67502d000000000000000406",
    canonical_key: "cleaning_service",
    display_name: "Cleaning Service",
    worker_type: "service_provider",
    description: "Residential deep cleaning and sanitization services.",
    supported_workflows: ["customer_to_provider"],
    is_active: true,
  },
];

describe("serviceCategoryApi", () => {
  it("requests GET /api/v1/service-categories with expected filters", async () => {
    const getSpy = vi.spyOn(apiClient, "get").mockResolvedValueOnce({
      data: { total_count: 3, categories: LIVE_CATEGORIES },
    });

    const data = await fetchServiceCategories({
      workerType: "service_provider",
      workflowType: "customer_to_provider",
      limit: 20,
    });

    expect(getSpy).toHaveBeenCalledWith("/api/v1/service-categories", {
      params: {
        worker_type: "service_provider",
        workflow_type: "customer_to_provider",
        limit: 20,
      },
    });
    expect(data.total_count).toBe(3);
  });

  it("formats category HTTP and network errors cleanly", () => {
    expect(
      formatCategoryApiError({ response: { status: 500, data: { detail: "Catalog down" } } })
    ).toBe("Catalog down");
    expect(formatCategoryApiError({ request: {} })).toContain(
      "Could not connect to the backend API"
    );
  });
});

describe("Public Marketplace LandingPage & Navigation", () => {
  it("renders navigation, hero CTAs, sections, and backend-driven categories", async () => {
    vi.spyOn(apiClient, "get").mockResolvedValueOnce({
      data: { total_count: LIVE_CATEGORIES.length, categories: LIVE_CATEGORIES },
    });

    render(
      <MemoryRouter initialEntries={["/"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    const nav = screen.getByRole("navigation", { name: "Primary navigation" });
    expect(within(nav).getByRole("link", { name: "Home" })).toBeInTheDocument();
    expect(within(nav).getByRole("link", { name: "Explore Services" })).toBeInTheDocument();
    expect(within(nav).getByRole("link", { name: "How It Works" })).toBeInTheDocument();
    expect(within(nav).getByRole("link", { name: "Become a Professional" })).toBeInTheDocument();
    expect(within(nav).getByRole("link", { name: "Login" })).toBeInTheDocument();
    expect(within(nav).getByRole("link", { name: "Get Started" })).toBeInTheDocument();

    expect(
      screen.getByRole("heading", { name: "Find Trusted Professionals Near You" })
    ).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Find a Professional" })).toHaveAttribute(
      "href",
      "/services"
    );
    expect(screen.getByRole("link", { name: "Join as a Professional" })).toHaveAttribute(
      "href",
      "/become-professional"
    );

    expect(await screen.findByText("Electrician")).toBeInTheDocument();
    expect(screen.getByText("Plumber")).toBeInTheDocument();
    expect(screen.getByText("Cleaning Service")).toBeInTheDocument();
    expect(screen.getAllByTestId("service-category-card")).toHaveLength(3);

    expect(screen.getByRole("heading", { name: "How It Works" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Why Choose Us" })).toBeInTheDocument();
    expect(screen.getByText("Workload-aware eligibility")).toBeInTheDocument();

    expect(
      screen.getByRole("heading", { name: "Become a Professional" })
    ).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "Register as a Professional" })
    ).toHaveAttribute("href", "/register");
    expect(
      screen.getByRole("link", { name: "View Onboarding Details" })
    ).toHaveAttribute("href", "/become-professional");
  });

  it("toggles responsive mobile menu accessibility state", async () => {
    vi.spyOn(apiClient, "get").mockResolvedValueOnce({
      data: { total_count: 1, categories: [LIVE_CATEGORIES[0]] },
    });

    render(
      <MemoryRouter initialEntries={["/"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    const toggle = screen.getByRole("button", { name: "Toggle navigation menu" });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    fireEvent.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    expect(await screen.findByText("Electrician")).toBeInTheDocument();
  });

  it("displays ErrorMessage with retry on catalog failure without inventing fake categories", async () => {
    const getSpy = vi
      .spyOn(apiClient, "get")
      .mockRejectedValueOnce({ request: {} })
      .mockResolvedValueOnce({
        data: { total_count: 1, categories: [LIVE_CATEGORIES[0]] },
      });

    render(
      <MemoryRouter initialEntries={["/"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Could not connect to the backend API"
    );
    expect(screen.queryAllByTestId("service-category-card")).toHaveLength(0);

    fireEvent.click(screen.getByRole("button", { name: "Try Again" }));

    await waitFor(() => {
      expect(getSpy).toHaveBeenCalledTimes(2);
    });
    expect(await screen.findByText("Electrician")).toBeInTheDocument();
  });

  it("displays EmptyState when backend returns zero active categories", async () => {
    vi.spyOn(apiClient, "get").mockResolvedValueOnce({
      data: { total_count: 0, categories: [] },
    });

    render(
      <MemoryRouter initialEntries={["/"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(await screen.findByText("No Active Categories Found")).toBeInTheDocument();
  });

  it("navigates honestly to Milestone 2 pending auth page on /login without fake auth", () => {
    render(
      <MemoryRouter initialEntries={["/login"]}>
        <AppRoutes />
      </MemoryRouter>
    );

    expect(screen.getByRole("heading", { name: "Account Sign In" })).toBeInTheDocument();
    expect(screen.getByText("Milestone 2 Pending")).toBeInTheDocument();
    expect(screen.queryByLabelText(/password/i)).not.toBeInTheDocument();
  });
});
