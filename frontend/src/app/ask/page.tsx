import ComingSoon from "@/components/ComingSoon";
import { features } from "@/lib/features";

export default function AskPage() {
  return (
    <ComingSoon feature={features[2]}>
      Example: &quot;Why did BTC drop last week?&quot; The chat will answer from
      the time-aware knowledge graph with links to the original articles.
    </ComingSoon>
  );
}
