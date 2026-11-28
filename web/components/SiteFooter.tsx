import { DropMark } from "@/components/Logo";
import { API_URL } from "@/lib/api/client";
import { t } from "@/lib/i18n/id";

const REPO_URL = process.env.NEXT_PUBLIC_REPO_URL ?? "https://github.com/RizMastah/setetes";
const DOCS_URL = API_URL.replace(/\/api\/v1$/, "/api/docs/");

export function SiteFooter() {
  return (
    <footer className="mt-auto border-t border-line bg-sunk/60">
      <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-8 sm:flex-row sm:items-start sm:justify-between sm:px-6">
        <p className="flex max-w-xl gap-3 text-[0.95rem] text-muted">
          <DropMark className="mt-0.5 h-5 w-5 shrink-0" />
          <span>{t.footer.disclaimer}</span>
        </p>
        <ul className="flex gap-5 text-[0.95rem] font-semibold">
          <li>
            <a className="inline-flex min-h-11 items-center underline-offset-4 hover:underline" href={REPO_URL}>
              {t.footer.repo}
            </a>
          </li>
          <li>
            <a className="inline-flex min-h-11 items-center underline-offset-4 hover:underline" href={DOCS_URL}>
              {t.footer.apiDocs}
            </a>
          </li>
        </ul>
      </div>
    </footer>
  );
}
