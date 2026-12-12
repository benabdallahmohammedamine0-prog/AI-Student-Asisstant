"use client";

import { useRouter } from "next/navigation";
import { LogOut } from "lucide-react";
import type { LanguageCode } from "@ai-study/shared";
import { apiPost } from "@/lib/api";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

export function UserMenu({
  name,
  email,
  locale,
  labels,
}: {
  name: string;
  email: string;
  locale: LanguageCode;
  labels: { menu: string; logout: string };
}) {
  const router = useRouter();

  async function logout() {
    await apiPost("/auth/logout");
    router.replace(`/${locale}/login`);
    router.refresh();
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        aria-label={labels.menu}
        className="grid size-9 place-items-center rounded-full bg-primary text-sm font-medium text-primary-foreground uppercase focus-visible:ring-3 focus-visible:ring-ring/50 focus-visible:outline-none"
      >
        {name.charAt(0)}
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-60">
        <DropdownMenuGroup>
          <DropdownMenuLabel className="flex flex-col gap-0.5 py-2">
            <span className="truncate text-sm font-medium text-foreground">{name}</span>
            <span className="truncate text-xs font-normal text-muted-foreground" dir="ltr">
              {email}
            </span>
          </DropdownMenuLabel>
        </DropdownMenuGroup>
        <DropdownMenuSeparator />
        <DropdownMenuItem onClick={logout}>
          <LogOut aria-hidden="true" />
          {labels.logout}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
