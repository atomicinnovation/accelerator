import {
  type LibraryAddress,
  setLink,
  setMemberLink,
} from "../../../api/library-document-address";
import type { OpenDocument } from "../../../api/open-document";
import { usePublishOpenSetMember } from "../../../api/open-set-member";
import type {
  PageHeader,
  SetPageDocument,
  SetResponse,
} from "../../../api/types";
import { useLibraryAddress } from "../../../api/use-library-address";
import {
  type OpenDocumentReading,
  useOpenDocument,
} from "../../../api/use-open-document";
import { DocumentLoading, DocumentMissing } from "../document-states";
import { errorMessage } from "../recovery/error-message";
import { LoadErrorSurface } from "../recovery/LoadErrorSurface";
import { NotFoundSurface } from "../recovery/NotFoundSurface";
import { DocumentArea } from "./DocumentArea";
import { NavigationSection } from "./NavigationSection";
import { PlainMemberListing } from "./PlainMemberListing";
import { SetNavigation } from "./SetNavigation";
import { SetPageLayout } from "./SetPageLayout";
import { SetMemberLinksProvider } from "./set-member-links";
import { SetUrlProvider } from "./set-url";

export function SetPage() {
  const address = useLibraryAddress();
  if (address === undefined) return <NotFoundSurface />;
  return <SetPageAt address={address} />;
}

function SetPageAt({ address }: { address: LibraryAddress }) {
  const reading = useOpenDocument(address);
  usePublishOpenSetMember(reading.watchedMember);
  const { lookup } = reading;
  switch (lookup.status) {
    case "resolving":
      return <DocumentLoading />;
    case "unreadable":
      return (
        <LoadErrorSurface
          knownType={address.type}
          errorMessage={errorMessage(lookup.error)}
        />
      );
    case "missing":
      return <DocumentMissing type={address.type} missing={lookup.missing} />;
    case "listing":
      return <OpenSet set={lookup.set} page={null} reading={reading} />;
    case "presented":
      return <OpenSet set={lookup.set} page={lookup.page} reading={reading} />;
  }
}

interface OpenSetProps {
  set: SetResponse;
  page: SetPageDocument | null;
  reading: OpenDocumentReading;
}

function OpenSet({ set, page, reading }: OpenSetProps) {
  const { type, id } = set.set;
  const header = page?.header ?? plainHeaderOf(set);
  const openPath = shownPathOf(reading.openDocument);
  return (
    <SetMemberLinksProvider
      linkToMember={(path) => setMemberLink(type, id, path)}
    >
      <SetUrlProvider
        link={setLink(type, id)}
        label={header.title}
        releaseDefault={reading.releaseDefault}
      >
        <SetPageLayout
          navigation={
            <SetNavigation type={type} header={header}>
              {page === null ? (
                <PlainMemberListing set={set} openPath={openPath} />
              ) : (
                page.sections.map((section, index) => (
                  <NavigationSection
                    // biome-ignore lint/suspicious/noArrayIndexKey: sections are positional and carry no identity
                    key={index}
                    section={section}
                    openPath={openPath}
                  />
                ))
              )}
            </SetNavigation>
          }
          document={<DocumentArea set={set} page={page} reading={reading} />}
        />
      </SetUrlProvider>
    </SetMemberLinksProvider>
  );
}

function plainHeaderOf(set: SetResponse): PageHeader {
  return { title: set.root.title || set.set.id, marks: [], meta: null };
}

function shownPathOf(openDocument: OpenDocument): string | null {
  return openDocument.shows === "member" ? openDocument.path : null;
}
