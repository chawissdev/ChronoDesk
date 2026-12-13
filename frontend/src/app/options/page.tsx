import ComingSoon from "@/components/ComingSoon";
import { features } from "@/lib/features";

export default function OptionsPage() {
  return (
    <ComingSoon feature={features[1]}>
      Open interest by strike (Call vs Put), put/call ratio and max pain per
      expiry will appear here once the Deribit snapshot job is running.
    </ComingSoon>
  );
}
