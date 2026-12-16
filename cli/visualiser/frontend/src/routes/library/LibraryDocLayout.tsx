import { Outlet } from "@tanstack/react-router";
import { useLibraryAddress } from "../../api/use-library-address";
import { LibraryDocView } from "./LibraryDocView";

export function LibraryDocLayout() {
  const address = useLibraryAddress();
  return address?.names === "set-member" ? <Outlet /> : <LibraryDocView />;
}
