import {
  Bell, BellRing, Bike, CheckCircle, ChefHat, Clock, Coffee, CookingPot, Flame, HandPlatter, MapPin,
  Package, PackageCheck, Pizza, ShoppingBag, Smile, Soup, Sparkles, ThumbsUp, Timer, Truck, Utensils,
  type LucideIcon,
} from 'lucide-react';

/** One step of a made-to-order shop's flow (e.g. "Started cooking"). */
export interface OrderStage {
  key?: string;
  label: string;
  icon: string;
}

/** Icons a shop can pick for a step. Keys must match backend/api/order_flow.py ALLOWED_ICONS. */
export const STAGE_ICONS: { key: string; label: string; Icon: LucideIcon }[] = [
  { key: 'check-circle', label: 'Accepted', Icon: CheckCircle },
  { key: 'thumbs-up', label: 'Thumbs up', Icon: ThumbsUp },
  { key: 'chef-hat', label: 'Chef', Icon: ChefHat },
  { key: 'cooking-pot', label: 'Cooking pot', Icon: CookingPot },
  { key: 'flame', label: 'Flame', Icon: Flame },
  { key: 'soup', label: 'Soup', Icon: Soup },
  { key: 'pizza', label: 'Pizza', Icon: Pizza },
  { key: 'coffee', label: 'Coffee', Icon: Coffee },
  { key: 'utensils', label: 'Utensils', Icon: Utensils },
  { key: 'hand-platter', label: 'Serving', Icon: HandPlatter },
  { key: 'timer', label: 'Timer', Icon: Timer },
  { key: 'clock', label: 'Clock', Icon: Clock },
  { key: 'package', label: 'Package', Icon: Package },
  { key: 'package-check', label: 'Packed', Icon: PackageCheck },
  { key: 'shopping-bag', label: 'Bag', Icon: ShoppingBag },
  { key: 'bell', label: 'Bell', Icon: Bell },
  { key: 'bell-ring', label: 'Ready bell', Icon: BellRing },
  { key: 'bike', label: 'Bike', Icon: Bike },
  { key: 'truck', label: 'Truck', Icon: Truck },
  { key: 'map-pin', label: 'Location', Icon: MapPin },
  { key: 'sparkles', label: 'Sparkles', Icon: Sparkles },
  { key: 'smile', label: 'Smile', Icon: Smile },
];

const ICON_BY_KEY: Record<string, LucideIcon> = Object.fromEntries(STAGE_ICONS.map((i) => [i.key, i.Icon]));

export function stageIcon(key?: string): LucideIcon {
  return (key && ICON_BY_KEY[key]) || CheckCircle;
}

/** Steps a new made-to-order shop starts with; the shop can rename, reorder, delete or add more. */
export const DEFAULT_ORDER_STAGES: OrderStage[] = [
  { label: 'Order accepted', icon: 'check-circle' },
  { label: 'Started cooking', icon: 'chef-hat' },
  { label: 'Food ready for pickup', icon: 'bell-ring' },
];
