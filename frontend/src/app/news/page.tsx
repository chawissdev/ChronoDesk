import ComingSoon from "@/components/ComingSoon";
import { features } from "@/lib/features";

export default function NewsPage() {
  return (
    <ComingSoon feature={features[0]}>
      News cards will appear here once the RSS collector is running. Filters:
      coin, time range, sentiment.
    </ComingSoon>
  );
}
