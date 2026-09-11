import math
from typing import List, Dict, Any, Optional, Tuple

class ReadingOrderEngine:
    """
    Computes reading order for Manga (Right-to-Left, Top-to-Bottom)
    and Webtoon / Manhwa (Top-to-Bottom, Left-to-Right).
    
    Generates:
      - panel_order: Sequence of panel IDs to read/display.
      - bubble_order: Sequence of bubble/box/sfx IDs in canonical reading flow.
    """

    def is_webtoon_aspect(self, img_w: int, img_h: int) -> bool:
        """Returns True if the image is a continuous vertical webtoon strip."""
        if img_w <= 0:
            return False
        return (img_h / float(img_w)) >= 2.25

    def determine_reading_order(
        self,
        panels: List[Dict[str, Any]],
        speech_bubbles: List[Dict[str, Any]],
        narration_boxes: Optional[List[Dict[str, Any]]] = None,
        sfx: Optional[List[Dict[str, Any]]] = None,
        reading_direction: str = "rtl",
        is_webtoon: Optional[bool] = None,
        img_w: int = 800,
        img_h: int = 1200
    ) -> Dict[str, Any]:
        """
        Determines canonical reading order:
        Returns:
          {
             "reading_direction": "rtl" or "ltr",
             "is_webtoon": bool,
             "panel_order": [0, 2, 1, ...],
             "bubble_order": [0, 3, 1, 2, ...]
          }
        """
        if is_webtoon is None:
            is_webtoon = self.is_webtoon_aspect(img_w, img_h)

        direction = "ltr" if (reading_direction == "ltr" or is_webtoon) else "rtl"

        # 1. Sort panels into tiers/rows
        ordered_panels = self._sort_panels(panels, direction=direction, is_webtoon=is_webtoon)
        panel_order = [p["id"] for p in ordered_panels]

        # 2. Collect all text items (bubbles, narration boxes, sfx)
        all_items = []
        for b in speech_bubbles:
            item = dict(b)
            item["_source_type"] = "speech_bubble"
            all_items.append(item)

        if narration_boxes:
            for nb in narration_boxes:
                item = dict(nb)
                item["_source_type"] = "narration_box"
                all_items.append(item)

        if sfx:
            for s in sfx:
                item = dict(s)
                item["_source_type"] = "sfx"
                all_items.append(item)

        # 3. Sort bubbles mapped to panel sequence
        ordered_items = self._sort_bubbles(all_items, ordered_panels, direction=direction)
        bubble_order = [it["id"] for it in ordered_items]

        return {
            "reading_direction": direction,
            "is_webtoon": is_webtoon,
            "panel_order": panel_order,
            "bubble_order": bubble_order,
            "ordered_panels": ordered_panels,
            "ordered_items": ordered_items
        }

    def _sort_panels(self, panels: List[Dict[str, Any]], direction: str = "rtl", is_webtoon: bool = False) -> List[Dict[str, Any]]:
        if not panels:
            return []
        if len(panels) == 1:
            return list(panels)

        # In Webtoon mode, panels are read sequentially from top to bottom
        if is_webtoon:
            sorted_by_y = sorted(panels, key=lambda p: (p["bbox"][0], p["bbox"][1]))
            return sorted_by_y

        # Manga (RTL) or Manhwa (LTR) tier-based grouping
        # Group panels into horizontal bands (tiers) where vertical overlap is significant
        unassigned = list(panels)
        # Sort top-to-bottom first by ymin
        unassigned.sort(key=lambda p: p["bbox"][0])

        tiers = []
        while unassigned:
            curr = unassigned.pop(0)
            c_ymin, c_xmin, c_ymax, c_xmax = curr["bbox"]
            c_h = max(1, c_ymax - c_ymin)

            tier = [curr]
            remaining = []
            for p in unassigned:
                p_ymin, p_xmin, p_ymax, p_xmax = p["bbox"]
                p_h = max(1, p_ymax - p_ymin)

                # Overlap on Y-axis
                y_overlap = max(0, min(c_ymax, p_ymax) - max(c_ymin, p_ymin))
                min_h = min(c_h, p_h)
                # Overlap ratio >= 35% indicates same comic panel row/tier
                if min_h > 0 and (y_overlap / min_h) >= 0.35:
                    tier.append(p)
                else:
                    remaining.append(p)
            unassigned = remaining

            # Sort within tier: Right-to-Left for Manga, Left-to-Right for Manhwa/Western
            if direction == "rtl":
                # Rightmost panel first (highest xmax)
                tier.sort(key=lambda p: -p["bbox"][3])
            else:
                # Leftmost panel first (lowest xmin)
                tier.sort(key=lambda p: p["bbox"][1])

            tiers.append(tier)

        # Flatten tiers
        result = []
        for tier in tiers:
            result.extend(tier)
        return result

    def _sort_bubbles(self, items: List[Dict[str, Any]], ordered_panels: List[Dict[str, Any]], direction: str = "rtl") -> List[Dict[str, Any]]:
        if not items:
            return []

        # Create panel rank map
        panel_rank = {p["id"]: idx for idx, p in enumerate(ordered_panels)}

        # Group items by parent panel
        panel_buckets: Dict[int, List[Dict[str, Any]]] = {}
        unmatched = []

        for it in items:
            pid = it.get("panel_id")
            if pid is not None and pid in panel_rank:
                panel_buckets.setdefault(pid, []).append(it)
            else:
                unmatched.append(it)

        # Sort items inside each panel
        sorted_all = []
        for panel in ordered_panels:
            pid = panel["id"]
            p_items = panel_buckets.get(pid, [])
            if not p_items:
                continue

            # Intra-panel sorting: group into vertical mini-tiers
            sorted_panel_items = self._sort_items_within_panel(p_items, direction=direction)
            sorted_all.extend(sorted_panel_items)

        # Append any unmatched items sorted by page reading order
        if unmatched:
            sorted_unmatched = self._sort_items_within_panel(unmatched, direction=direction)
            sorted_all.extend(sorted_unmatched)

        return sorted_all

    def _sort_items_within_panel(self, items: List[Dict[str, Any]], direction: str = "rtl") -> List[Dict[str, Any]]:
        if len(items) <= 1:
            return list(items)

        # Group into horizontal mini-lines
        unassigned = list(items)
        unassigned.sort(key=lambda it: it["bbox"][0])  # ymin

        lines = []
        while unassigned:
            curr = unassigned.pop(0)
            c_ymin, c_xmin, c_ymax, c_xmax = curr["bbox"]
            c_h = max(1, c_ymax - c_ymin)

            line = [curr]
            remaining = []
            for it in unassigned:
                i_ymin, i_xmin, i_ymax, i_xmax = it["bbox"]
                i_h = max(1, i_ymax - i_ymin)

                y_overlap = max(0, min(c_ymax, i_ymax) - max(c_ymin, i_ymin))
                min_h = min(c_h, i_h)
                if min_h > 0 and (y_overlap / min_h) >= 0.35:
                    line.append(it)
                else:
                    remaining.append(it)
            unassigned = remaining

            # Sort within line
            if direction == "rtl":
                # Right to Left: highest xmax first
                line.sort(key=lambda it: -it["bbox"][3])
            else:
                # Left to Right: lowest xmin first
                line.sort(key=lambda it: it["bbox"][1])

            lines.append(line)

        ordered = []
        for l in lines:
            ordered.extend(l)
        return ordered

reading_order_engine = ReadingOrderEngine()
