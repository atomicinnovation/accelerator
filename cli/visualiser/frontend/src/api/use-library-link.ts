import {
  type LibraryDocument,
  type LibraryLink,
  libraryLink,
} from "./library-document-address";
import { useSetDeclarations } from "./use-set-declarations";

export function useLibraryLink(): (document: LibraryDocument) => LibraryLink {
  const declarations = useSetDeclarations();
  return (document) =>
    libraryLink(
      document,
      declarations.status === "known"
        ? declarations.setDeclarationOf(document.type)
        : null,
    );
}
