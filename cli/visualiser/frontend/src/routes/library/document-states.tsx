import type { DocTypeKey } from "../../api/types";
import type { MissingDocument } from "../../api/use-library-document";
import { Page } from "../../components/Page/Page";
import { NotFoundSurface } from "./recovery/NotFoundSurface";

export function DocumentMissing({
  type,
  missing,
}: {
  type: DocTypeKey;
  missing: MissingDocument;
}) {
  switch (missing.names) {
    case "page":
      return <NotFoundSurface />;
    case "document":
      return (
        <NotFoundSurface
          missingDocument={missing.documentId}
          knownType={type}
        />
      );
    case "path":
      return (
        <NotFoundSurface
          missingDocument={missing.path}
          knownType={type}
          suggestNearbyDocuments={false}
        />
      );
    case "member":
      return (
        <NotFoundSurface
          missingDocument={missing.memberPath}
          knownType={type}
          suggestNearbyDocuments={false}
          inSet={missing.set}
        />
      );
  }
}

export function DocumentLoading() {
  return (
    <Page title="Loading…">
      <p>Loading…</p>
    </Page>
  );
}
