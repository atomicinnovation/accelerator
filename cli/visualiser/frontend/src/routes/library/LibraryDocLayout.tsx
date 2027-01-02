import { Outlet } from "@tanstack/react-router";
import { useLibraryAddress } from "../../api/use-library-address";
import { useSetDeclarations } from "../../api/use-set-declarations";
import { DocumentLoading } from "./document-states";
import { LibraryDocView } from "./LibraryDocView";
import { SetPage } from "./set-page/SetPage";

export function LibraryDocLayout() {
  const address = useLibraryAddress();
  const declarations = useSetDeclarations();
  if (declarations.status === "pending") return <DocumentLoading />;
  const presentation =
    address && declarations.status === "known"
      ? declarations.setDeclarationOf(address.type)?.presentation
      : undefined;
  if (presentation === "set-page") return <SetPage />;
  return address?.names === "set-member" ? <Outlet /> : <LibraryDocView />;
}
