"use client";

import { useEffect, useState } from "react";

import { Field, inputClass } from "@/components/Field";
import { publicApi } from "@/lib/api/public";
import type { Region } from "@/lib/api/types";
import { t } from "@/lib/i18n/id";

function useRegions(level: Region["level"], parent?: number | null) {
  const [rows, setRows] = useState<Region[]>([]);
  useEffect(() => {
    if (level !== "city" && !parent) return;
    let live = true;
    publicApi
      .regions(level === "city" ? { level } : { level, parent: parent ?? undefined })
      .then((r) => live && setRows(r))
      .catch(() => live && setRows([]));
    return () => {
      live = false;
    };
  }, [level, parent]);
  return level !== "city" && !parent ? [] : rows;
}

interface Props {
  value: number | null;
  onChange: (kelurahanId: number | null) => void;
  error?: string;
}

/** City → kecamatan → kelurahan cascading selects. */
export function RegionSelect({ value, onChange, error }: Props) {
  const [city, setCity] = useState<number | null>(null);
  const [kecamatan, setKecamatan] = useState<number | null>(null);
  const cities = useRegions("city");
  const kecamatans = useRegions("kecamatan", city);
  const kelurahans = useRegions("kelurahan", kecamatan);

  const select = (
    label: string,
    rows: Region[],
    current: number | null,
    set: (v: number | null) => void,
    disabled: boolean,
    err?: string,
    help?: string,
  ) => (
    <Field label={label} error={err} help={help}>
      {(p) => (
        <select
          {...p}
          className={`${inputClass} disabled:opacity-60`}
          value={current ?? ""}
          disabled={disabled}
          onChange={(e) => set(e.target.value ? Number(e.target.value) : null)}
        >
          <option value="">{t.auth.choose}</option>
          {rows.map((r) => (
            <option key={r.id} value={r.id}>
              {r.name}
            </option>
          ))}
        </select>
      )}
    </Field>
  );

  return (
    <div className="flex flex-col gap-5">
      {select(
        t.auth.city,
        cities,
        city,
        (v) => {
          setCity(v);
          setKecamatan(null);
          onChange(null);
        },
        false,
      )}
      {select(
        t.auth.kecamatan,
        kecamatans,
        kecamatan,
        (v) => {
          setKecamatan(v);
          onChange(null);
        },
        !city,
      )}
      {select(t.auth.kelurahan, kelurahans, value, onChange, !kecamatan, error, t.auth.regionHelp)}
    </div>
  );
}
