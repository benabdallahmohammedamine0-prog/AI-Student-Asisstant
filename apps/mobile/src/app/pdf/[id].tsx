import { Stack, useLocalSearchParams } from "expo-router";
import { type ComponentRef, useEffect, useRef, useState } from "react";
import { Image, PixelRatio, ScrollView, StyleSheet, View } from "react-native";
import { GestureDetector, usePinchGesture } from "react-native-gesture-handler";
import { colors } from "@/constants/theme";
import { Button, ErrorText, Loading, Muted, Screen } from "@/components/ui";
import { fill } from "@/i18n/strings";
import { apiGet, apiImage } from "@/lib/api";
import { useSession } from "@/lib/session";

interface PagesOut {
  page_count: number | null;
  pages: { number: number; width: number | null; height: number | null }[];
}

interface Shown {
  page: number;
  uri: string;
  width: number; // page size in PDF points, the unit of the passage box
  height: number;
}

// Zoom steps of the +/- buttons; a pinch can stop anywhere between the ends.
const ZOOMS = [1, 1.5, 2, 3];
const MIN_ZOOM = ZOOMS[0];
const MAX_ZOOM = ZOOMS[ZOOMS.length - 1];
// Same widths as the server (app/pdf/render.py), so zooming only fetches a new image
// when a sharper one exists.
const IMAGE_WIDTHS = [480, 720, 960, 1280, 1920];

const clamp = (z: number) => Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, z));
const imageWidth = (pixels: number) =>
  IMAGE_WIDTHS.find((w) => w >= pixels) ?? IMAGE_WIDTHS[IMAGE_WIDTHS.length - 1];

/** "l,t,r,b;l,t,r,b" from the route params; malformed boxes are left out. */
function parseBoxes(raw: string | undefined): number[][] {
  return (raw ?? "")
    .split(";")
    .map((box) => box.split(",").map(Number))
    .filter((box) => box.length === 4 && box.every(Number.isFinite));
}

/**
 * The PDF, one page at a time, with the cited passages highlighted (spec §6.4). The server
 * renders the page as an image, so the app needs no native PDF module; the box comes from
 * the same extraction as the page size, so it lines up at any width and zoom.
 */
export default function PdfScreen() {
  const params = useLocalSearchParams<{ id: string; page?: string; boxes?: string }>();
  const { t } = useSession();
  const id = params.id;
  const target = Math.max(1, Number(params.page) || 1);
  const boxes = parseBoxes(params.boxes);

  const [page, setPage] = useState(target);
  const [count, setCount] = useState<number | null>(null);
  const [frame, setFrame] = useState(0);
  const [zoom, setZoom] = useState(1);
  // Live scale while two fingers pinch; applied to `zoom` when they lift.
  const [pinch, setPinch] = useState(1);
  const [shown, setShown] = useState<Shown | null>(null);
  const [failedPage, setFailedPage] = useState<number | null>(null);
  const vertical = useRef<ComponentRef<typeof ScrollView>>(null);
  const horizontal = useRef<ComponentRef<typeof ScrollView>>(null);

  // A sharper image only when the zoomed page needs one (and a server width exists).
  const wanted = frame ? imageWidth(Math.round(frame * zoom * PixelRatio.get())) : 0;

  useEffect(() => {
    if (!wanted) return;
    let cancelled = false;
    void (async () => {
      const [info, uri] = await Promise.all([
        apiGet<PagesOut>(`/documents/${id}/pages?first=${page}&last=${page}`),
        apiImage(`/documents/${id}/pages/${page}/image?width=${wanted}`),
      ]);
      if (cancelled) return;
      const size = info.ok ? info.data.pages[0] : undefined;
      if (info.ok) setCount(info.data.page_count);
      if (uri && size?.width && size.height) {
        setShown({ page, uri, width: size.width, height: size.height });
        setFailedPage(null);
      } else {
        setFailedPage(page);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [id, page, wanted]);

  // While a sharper image loads, the current one is shown enlarged.
  const ready = shown?.page === page ? shown : null;
  const width = frame * zoom;
  const scale = ready ? width / ready.width : 0;
  const marks = ready && page === target ? boxes : [];
  const first = marks[0]; // the highest one on the page

  // Keep the first highlighted passage in view, on arrival and after each zoom.
  useEffect(() => {
    if (!first || !scale) return;
    vertical.current?.scrollTo({ y: Math.max(0, first[1] * scale - 120), animated: true });
    horizontal.current?.scrollTo({ x: Math.max(0, first[0] * scale - 24), animated: true });
  }, [first, scale]);

  const pinchGesture = usePinchGesture({
    // Plain React state: the page is one image, re-rendering it per frame is cheap.
    runOnJS: true,
    onUpdate: (e) => setPinch(e.scale),
    onDeactivate: (e) => {
      setZoom((z) => clamp(z * e.scale));
      setPinch(1);
    },
  });

  function step(direction: 1 | -1) {
    setZoom((z) => {
      const next =
        direction > 0 ? ZOOMS.find((s) => s > z + 0.01) : [...ZOOMS].reverse().find((s) => s < z - 0.01);
      return next ?? z;
    });
  }

  // During a pinch the page is scaled visually; the real layout follows on release.
  const live = clamp(zoom * pinch) / zoom;

  return (
    <Screen scroll={false}>
      <Stack.Screen options={{ title: t.pdf }} />
      <View style={styles.bar}>
        <Button
          variant="outline"
          label={t.prevPage}
          disabled={page <= 1}
          onPress={() => setPage((p) => p - 1)}
        />
        <Muted>{count ? fill(t.pageOf, { n: page, total: count }) : t.loading}</Muted>
        <Button
          variant="outline"
          label={t.nextPage}
          disabled={!count || page >= count}
          onPress={() => setPage((p) => p + 1)}
        />
      </View>
      <View style={styles.bar}>
        <Button
          variant="ghost"
          label="−"
          accessibilityLabel={t.zoomOut}
          disabled={zoom <= MIN_ZOOM}
          onPress={() => step(-1)}
        />
        <Muted>{fill(t.zoomLevel, { n: Math.round(zoom * 100) })}</Muted>
        <Button
          variant="ghost"
          label="+"
          accessibilityLabel={t.zoomIn}
          disabled={zoom >= MAX_ZOOM}
          onPress={() => step(1)}
        />
      </View>
      <ScrollView
        ref={vertical}
        style={{ flex: 1 }}
        contentContainerStyle={{ paddingBottom: 24 }}
        onLayout={(e) => setFrame(Math.floor(e.nativeEvent.layout.width))}
      >
        {failedPage === page ? (
          <ErrorText>{t.pdfError}</ErrorText>
        ) : ready ? (
          // Boxes use a top-left origin: the page stays left to right in every language.
          <ScrollView
            ref={horizontal}
            horizontal
            style={{ direction: "ltr" }}
            showsHorizontalScrollIndicator={zoom > 1}
          >
            <GestureDetector gesture={pinchGesture}>
              <View
                style={[
                  styles.page,
                  {
                    width,
                    height: width * (ready.height / ready.width),
                    transform: [{ scale: live }],
                  },
                ]}
              >
                <Image
                  source={{ uri: ready.uri }}
                  style={StyleSheet.absoluteFill}
                  accessibilityLabel={fill(t.pageOf, { n: page, total: count ?? page })}
                />
                {marks.map((mark) => (
                  <View
                    key={mark.join()}
                    pointerEvents="none"
                    style={[
                      styles.mark,
                      {
                        left: mark[0] * scale - 3,
                        top: mark[1] * scale - 3,
                        width: (mark[2] - mark[0]) * scale + 6,
                        height: (mark[3] - mark[1]) * scale + 6,
                      },
                    ]}
                  />
                ))}
              </View>
            </GestureDetector>
          </ScrollView>
        ) : (
          <Loading label={t.loading} />
        )}
      </ScrollView>
    </Screen>
  );
}

const styles = StyleSheet.create({
  bar: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
    marginBottom: 8,
  },
  page: {
    backgroundColor: colors.white,
    borderWidth: 1,
    borderColor: colors.border,
  },
  // The highlighter on the cited passage, as on the website.
  mark: {
    position: "absolute",
    backgroundColor: "rgba(255, 230, 107, 0.45)",
    borderWidth: 1,
    borderColor: colors.highlight,
    borderRadius: 2,
  },
});
