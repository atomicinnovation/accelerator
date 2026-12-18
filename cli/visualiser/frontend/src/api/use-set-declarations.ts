import { useQuery } from "@tanstack/react-query";
import { fetchTypes } from "./fetch";
import { queryKeys } from "./query-keys";
import type { DocTypeKey, DocTypeSet } from "./types";

export type SetDeclarations =
  | { status: "pending" }
  | { status: "unreadable"; error: unknown }
  | {
      status: "known";
      setDeclarationOf: (type: DocTypeKey) => DocTypeSet | null;
    };

export function useSetDeclarations(): SetDeclarations {
  const types = useQuery({ queryKey: queryKeys.types(), queryFn: fetchTypes });
  if (types.data !== undefined) {
    const docTypes = types.data;
    return {
      status: "known",
      setDeclarationOf: (type) =>
        docTypes.find((docType) => docType.key === type)?.set ?? null,
    };
  }
  if (types.isError) return { status: "unreadable", error: types.error };
  return { status: "pending" };
}
