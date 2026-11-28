import { authRequest, request, tokens } from "./client";
import type {
  Booking,
  Donation,
  DonorProfile,
  Eligibility,
  Me,
  Paginated,
  RegisterInput,
  TokenPair,
  UrgentRequest,
} from "./types";

const json = (body: unknown) => JSON.stringify(body);

export const authApi = {
  async login(email: string, password: string) {
    const pair = await request<TokenPair>("/auth/token/", { method: "POST", body: json({ email, password }) });
    tokens.set(pair);
    return pair;
  },
  register: (input: RegisterInput) =>
    request<DonorProfile>("/auth/register/", { method: "POST", body: json(input) }),
  async logout() {
    const refresh = tokens.refresh;
    tokens.clear();
    if (refresh) await request("/auth/logout/", { method: "POST", body: json({ refresh }) }).catch(() => {});
  },
};

export const donorApi = {
  me: () => authRequest<Me>("/me/"),
  eligibility: () => authRequest<Eligibility>("/me/eligibility/"),
  updateProfile: (patch: Partial<Pick<DonorProfile, "weight_kg" | "region" | "consent_notifications">> & {
    phone?: string;
  }) => authRequest<DonorProfile>("/me/profile/", { method: "PATCH", body: json(patch) }),
  deleteAccount: async () => {
    await authRequest<void>("/me/", { method: "DELETE" });
    tokens.clear();
  },
  donations: () => authRequest<Paginated<Donation>>("/me/donations/", { query: { page_size: 100 } }),
  bookings: () => authRequest<Paginated<Booking>>("/bookings/", { query: { page_size: 50 } }),
  book: (slotId: number) => authRequest<Booking>("/bookings/", { method: "POST", body: json({ slot_id: slotId }) }),
  cancelBooking: (id: number) => authRequest<Booking>(`/bookings/${id}/cancel/`, { method: "POST" }),
  urgentRequests: () => authRequest<Paginated<UrgentRequest>>("/urgent-requests/"),
  respond: (id: number, status: "coming" | "declined") =>
    authRequest<UrgentRequest>(`/urgent-requests/${id}/respond/`, { method: "POST", body: json({ status }) }),
};
