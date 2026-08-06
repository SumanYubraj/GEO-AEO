import BrandSwitcher from "./BrandSwitcher";
import QuotaBadge from "./QuotaBadge";
import NotificationBell from "./NotificationBell";
import UserMenu from "./UserMenu";

export default function TopBar() {
  return (
    <div className="h-14 flex items-center justify-between gap-4 px-4 sm:px-6 border-b border-gray-100 bg-white sticky top-0 z-10">
      <BrandSwitcher />
      <div className="flex items-center gap-2">
        <QuotaBadge />
        <NotificationBell />
        <UserMenu />
      </div>
    </div>
  );
}
