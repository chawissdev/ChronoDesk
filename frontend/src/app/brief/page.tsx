import ComingSoon from "@/components/ComingSoon";
import { features } from "@/lib/features";

export default function BriefPage() {
  return (
    <ComingSoon feature={features[3]}>
      Each morning&apos;s brief (top news, options changes, prices) will be
      listed here, newest first, with a source for every sentence.
    </ComingSoon>
  );
}
