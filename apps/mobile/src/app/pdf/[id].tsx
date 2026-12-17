import { Stack, useLocalSearchParams } from "expo-router";
import { type ComponentRef, useEffect, useRef, useState } from "react";
import { Image, PixelRatio, ScrollView, StyleSheet, View } from "react-native";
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

/** "l,t,r,b" from the route params; null when absent or malformed. */
function parseBox(raw: string | undefined): number[] | null {
  const box = raw?.split(",").map(Number);
  return box?.length === 4 && box.every(Number.isFinite) ? box : null;
}

/**
 * The PDF, one page at a time, with the cited passage highlighted (spec §6.4). The server
 * renders the page as an image, so the app needs no native PDF module; the box comes from
 * the same extraction as the page size, so it lines up whatever the screen width.
 */
export default function PdfScreen() {
  const params = useLocalSearchParams<{ id: string; page?: string; bbox?: string }>();
  const { t } = useSession();
  const id = params.id;
  const target = Math.max(1, Number(params.page) || 1);
  const box = parseBox(params.bbox);

  const [page, setPage] = useState(target);
  const [count, setCount] = useState<number | null>(null);
  const [frame, setFrame] = useState(0);
  const [shown, setShown] = useState<Shown | null>(null);
  const [failedPage, setFailedPage] = useState<number | null>(null);
  const scroll = useRef<ComponentRef<typeof ScrollView>>(null);

  // Load the page once the frame width is known (to ask for a sharp enough image).
  useEffect(() => {
    if (!frame) return;
    let cancelled = false;
    void (async () => {
      const [info, uri] = await Promise.all([
        apiGet<PagesOut>(`/documents/${id}/pages?first=${page}&last=${page}`),
        apiImage(
          `/documents/${id}/pages/${page}/image?width=${Math.round(frame * PixelRatio.get())}`,
        ),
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
  }, [id, page, frame]);

  const ready = shown?.page === page ? shown : null;
  const scale = ready ? frame / ready.width : 0;
  const mark = ready && box && page === target ? box : null;

  // Bring the highlighted passage into view.
  useEffect(() => {
    if (mark && scale) scroll.current?.scrollTo({ y: Math.max(0, mark[1] * scale - 120), animated: true });
  }, [mark, scale]);

  return (
    <Screen scroll={false}>
      <Stack.Screen options={{ title: t.pdf }} />
      <View style={styles.nav}>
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
      <ScrollView ref={scroll} style={{ flex: 1 }} contentContainerStyle={{ paddingBottom: 24 }}>
        <View onLayout={(e) => setFrame(Math.floor(e.nativeEvent.layout.width))}>
          {failedPage === page ? (
            <ErrorText>{t.pdfError}</ErrorText>
          ) : ready ? (
            // Boxes use a top-left origin: the page stays left to right in every language.
            <View style={[styles.page, { height: frame * (ready.height / ready.width), direction: "ltr" }]}>
              <Image
                source={{ uri: ready.uri }}
                style={StyleSheet.absoluteFill}
                accessibilityLabel={fill(t.pageOf, { n: page, total: count ?? page })}
              />
              {mark && (
                <View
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
              )}
            </View>
          ) : (
            <Loading label={t.loading} />
          )}
        </View>
      </ScrollView>
    </Screen>
  );
}

const styles = StyleSheet.create({
  nav: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
    marginBottom: 12,
  },
  page: {
    width: "100%",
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
