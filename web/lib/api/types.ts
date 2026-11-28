// Types mirror the Django REST API (see /api/docs/ on the backend).

export type BloodType = "A+" | "A-" | "B+" | "B-" | "AB+" | "AB-" | "O+" | "O-";
export type DonorBloodType = BloodType | "unknown";
export type Component = "WB" | "PRC" | "TC" | "FFP";
export type StockStatus = "safe" | "low" | "critical";

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface ApiErrorBody {
  error: { code: string; message: string; details: Record<string, unknown> };
}

export interface Region {
  id: number;
  name: string;
  level: "city" | "kecamatan" | "kelurahan";
  parent: number | null;
}

export interface BloodUnit {
  id: number;
  name: string;
  address: string;
  region: number;
  city: string;
  phone: string;
  email: string;
  opening_hours: string;
  stock_low_threshold: number;
  stock_critical_threshold: number;
}

export interface StockLevel {
  blood_type: BloodType;
  component: Component;
  quantity: number;
  status: StockStatus;
  updated_at: string;
}

export interface UnitStock {
  unit_id: number;
  unit_name: string;
  city: string;
  low_threshold: number;
  critical_threshold: number;
  updated_at: string | null;
  is_stale: boolean;
  levels: StockLevel[];
}

export interface Area {
  kelurahan: string | null;
  kecamatan: string | null;
  city: string | null;
}

export interface EventSummary {
  id: number;
  title: string;
  unit: { id: number; name: string };
  location_name: string;
  address: string;
  region: number;
  area: Area;
  date: string;
  start_time: string;
  end_time: string;
  status: "draft" | "published" | "completed" | "cancelled";
  total_capacity: number;
  remaining_slots: number;
}

export interface Slot {
  id: number;
  start_time: string;
  capacity: number;
  booked_count: number;
  remaining: number;
  is_full: boolean;
}

export interface EventDetail extends EventSummary {
  map_url: string;
  slots: Slot[];
}

export interface Policy {
  min_age: number;
  max_age: number;
  min_weight_kg: number;
  interval_days: number;
  max_donations_per_12_months: number;
  cancellation_cutoff_hours: number;
  urgent_cooldown_days: number;
  updated_at: string;
  is_demo_configurable: boolean;
}

export interface DonorProfile {
  id: number;
  email: string;
  full_name: string;
  birth_date: string;
  sex: "M" | "F";
  blood_type: DonorBloodType;
  weight_kg: string;
  region: number;
  region_detail: { id: number; name: string; level: Region["level"] }[];
  phone_masked: string | null;
  consent_notifications: boolean;
  next_eligible_date: string | null;
}

export interface Me {
  id: number;
  email: string;
  role: "donor" | "staff" | "admin" | "user";
  donor_profile: DonorProfile | null;
}

export type EligibilityReason =
  | "age_out_of_range"
  | "weight_below_minimum"
  | "deferred"
  | "interval_not_met"
  | "annual_limit_reached"
  | "profile_incomplete";

export interface Eligibility {
  eligible: boolean;
  next_eligible_date: string | null;
  days_until_eligible: number | null;
  reasons: EligibilityReason[];
  checked_on: string;
  policy: Pick<Policy, "min_age" | "max_age" | "min_weight_kg" | "interval_days" | "max_donations_per_12_months">;
}

export interface Booking {
  id: number;
  status: "booked" | "checked_in" | "donated" | "no_show" | "cancelled";
  slot: { id: number; start_time: string };
  event: EventSummary;
  created_at: string;
  can_cancel: boolean;
  cancel_deadline: string;
}

export interface Donation {
  id: number;
  date: string;
  unit_name: string;
  event_title: string | null;
  component: Component;
  volume_ml: number | null;
  outcome: "completed" | "deferred";
  deferral_until: string | null;
  deferral_reason: "low_hb" | "blood_pressure" | "recent_illness" | "other" | "";
}

export interface UrgentRequest {
  id: number;
  unit: { id: number; name: string };
  unit_address: string;
  blood_type: BloodType;
  component: Component;
  bags_needed: number;
  deadline: string;
  status: "open" | "fulfilled" | "expired" | "cancelled";
  my_response: "coming" | "declined" | null;
}

export interface TokenPair {
  access: string;
  refresh: string;
}

export interface RegisterInput {
  email: string;
  password: string;
  full_name: string;
  birth_date: string;
  sex: "M" | "F";
  blood_type: DonorBloodType;
  weight_kg: string;
  region: number;
  phone?: string;
  consent_notifications: boolean;
}
