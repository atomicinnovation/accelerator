import { useRouter } from "@tanstack/react-router";
import { useEffect } from "react";

export const APP_TAB_TITLE = "Accelerator · Visualiser";

function titleTheTab(): void {
  document.title = APP_TAB_TITLE;
}

export function useTabTitle(): void {
  const router = useRouter();

  useEffect(() => {
    titleTheTab();
    return router.subscribe("onResolved", titleTheTab);
  }, [router]);
}
