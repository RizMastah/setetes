import { request } from "./client";
import type { BloodUnit, EventDetail, EventSummary, Paginated, Policy, Region, UnitStock } from "./types";

export interface EventFilters {
  city?: string;
  kecamatan?: string;
  date_from?: string;
  date_to?: string;
  page?: string;
}

export const publicApi = {
  stockBoard: () => request<UnitStock[]>("/stock/"),
  units: () => request<BloodUnit[]>("/units/"),
  regions: (query: { level?: Region["level"]; parent?: number } = {}) =>
    request<Region[]>("/regions/", { query }),
  events: (filters: EventFilters = {}, pageSize = 20) =>
    request<Paginated<EventSummary>>("/events/", { query: { ...filters, page_size: pageSize } }),
  event: (id: number | string) => request<EventDetail>(`/events/${id}/`),
  policy: () => request<Policy>("/policy/"),
};
