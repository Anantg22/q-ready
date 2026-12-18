import { Asset, RoadmapItem } from "@/lib/api";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { unique } from "@/lib/risk-math";
import { FilterSelect, Badge, Empty } from "@/components/common";

export function RoadmapView({
  items,
  allItems,
  assets,
  filters,
  setters,
}: {
  items: RoadmapItem[];
  allItems: RoadmapItem[];
  assets: Asset[];
  filters: { asset: string; priority: string };
  setters: { setAsset: (value: string) => void; setPriority: (value: string) => void };
}) {
  const timeframes = ["Immediate", "Short Term", "Medium Term", "Long Term"];
  return (
    <div className="space-y-4">
      <Card>
        <CardHeader>
          <CardTitle>Migration Roadmap</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="mb-4 grid gap-3 md:grid-cols-2">
            <FilterSelect
              label="Asset"
              value={filters.asset}
              options={assets.map((item) => item.asset_name)}
              onChange={setters.setAsset}
            />
            <FilterSelect
              label="Priority"
              value={filters.priority}
              options={unique(allItems.map((item) => item.priority))}
              onChange={setters.setPriority}
            />
          </div>
          <div className="grid gap-4 xl:grid-cols-4">
            {timeframes.map((timeframe, index) => (
              <div key={timeframe} className="relative rounded-md border border-border bg-[#07111f] p-4">
                <div className="mb-4 flex items-center justify-between">
                  <h3 className="text-lg font-semibold tracking-normal">{timeframe}</h3>
                  {index < timeframes.length - 1 && <span className="hidden text-cyan-200 xl:inline">?</span>}
                </div>
                <div className="space-y-3">
                  {items
                    .filter((item) => item.timeframe === timeframe)
                    .map((item) => (
                      <RoadmapCard key={item.id} item={item} />
                    ))}
                  {items.filter((item) => item.timeframe === timeframe).length === 0 && (
                    <Empty text="No roadmap items for this stage." />
                  )}
                </div>
              </div>
            ))}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}

export function RoadmapCard({ item }: { item: RoadmapItem }) {
  return (
    <div className="rounded-md border border-border bg-[#091727] p-3 text-sm">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-medium">{item.title}</p>
          <p className="mt-1 text-xs text-muted-foreground">{item.asset}</p>
        </div>
        <Badge label={item.priority} />
      </div>
      <p className="mt-3 leading-6 text-muted-foreground">{item.description}</p>
      <div className="mt-3 grid gap-2 text-xs text-muted-foreground">
        <p>
          <span className="text-foreground">Rationale:</span> {item.rationale}
        </p>
        <p>
          <span className="text-foreground">Impact:</span> {item.impact} ?{" "}
          <span className="text-foreground">Effort:</span> {item.effort} ?{" "}
          <span className="text-foreground">Status:</span> {item.status}
        </p>
      </div>
    </div>
  );
}
