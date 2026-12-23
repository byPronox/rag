"use client"

import { Bar, BarChart, CartesianGrid, Rectangle, XAxis, YAxis } from "recharts"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart"
import type { SystemMetrics } from "@/lib/api"
import { formatBucket, formatCompact } from "@/lib/format"

const SEGMENT_GAP = 2
const ROUNDED_TOP: [number, number, number, number] = [4, 4, 0, 0]

const chatConfig = { chats: { label: "Chat questions", color: "#4f46e5" } } satisfies ChartConfig
const searchConfig = {
  with_results: { label: "With results", color: "#4f46e5" },
  without_results: { label: "Without results", color: "#eb6834" },
} satisfies ChartConfig

type UsageData = Pick<SystemMetrics, "timeline" | "bucket">

function UsageBarChart({ data, bucket, config, children, showLegend = false }: {
  data: { start: string }[]
  bucket: SystemMetrics["bucket"]
  config: ChartConfig
  children: React.ReactNode
  showLegend?: boolean
}) {
  return (
    <ChartContainer config={config} className="aspect-auto h-56 w-full">
      <BarChart data={data} maxBarSize={24} margin={{ top: 8, right: 0, bottom: 0, left: 0 }}>
        <CartesianGrid vertical={false} />
        <XAxis
          dataKey="start"
          tickFormatter={(start: string) => formatBucket(start, bucket)}
          tickLine={false}
          axisLine={false}
          minTickGap={24}
        />
        <YAxis
          width={40}
          allowDecimals={false}
          tickFormatter={(value: number) => formatCompact(value)}
          tickLine={false}
          axisLine={false}
        />
        <ChartTooltip
          content={
            <ChartTooltipContent
              className="min-w-44"
              labelFormatter={(_, payload) => formatBucket(payload[0].payload.start, bucket, true)}
            />
          }
        />
        {showLegend && <ChartLegend content={<ChartLegendContent />} />}
        {children}
      </BarChart>
    </ChartContainer>
  )
}

function EmptyChart({ text }: { text: string }) {
  return (
    <div className="flex h-56 items-center justify-center rounded-md border border-dashed text-sm text-muted-foreground">
      {text}
    </div>
  )
}

export function ChatActivityChart({ timeline, bucket }: UsageData) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Chat Activity</CardTitle>
        <CardDescription>Questions answered by the assistant, by {bucket}</CardDescription>
      </CardHeader>
      <CardContent>
        {timeline.some((point) => point.chats > 0) ? (
          <UsageBarChart data={timeline} bucket={bucket} config={chatConfig}>
            <Bar dataKey="chats" fill="var(--color-chats)" radius={ROUNDED_TOP} />
          </UsageBarChart>
        ) : (
          <EmptyChart text="No chat questions in this period." />
        )}
      </CardContent>
    </Card>
  )
}

export function SearchVolumeChart({ timeline, bucket }: UsageData) {
  const data = timeline.map((point) => ({
    start: point.start,
    with_results: point.searches - point.searches_without_results,
    without_results: point.searches_without_results,
  }))

  return (
    <Card>
      <CardHeader>
        <CardTitle>Search Volume</CardTitle>
        <CardDescription>Semantic searches with and without results, by {bucket}</CardDescription>
      </CardHeader>
      <CardContent>
        {timeline.some((point) => point.searches > 0) ? (
          <UsageBarChart data={data} bucket={bucket} config={searchConfig} showLegend>
            <Bar
              dataKey="with_results"
              stackId="searches"
              fill="var(--color-with_results)"
              shape={(props: any) => (
                <Rectangle {...props} radius={props.payload.without_results > 0 ? 0 : ROUNDED_TOP} />
              )}
            />
            <Bar
              dataKey="without_results"
              stackId="searches"
              fill="var(--color-without_results)"
              shape={(props: any) => (
                <Rectangle {...props} height={Math.max(props.height - SEGMENT_GAP, 1)} radius={ROUNDED_TOP} />
              )}
            />
          </UsageBarChart>
        ) : (
          <EmptyChart text="No searches in this period." />
        )}
      </CardContent>
    </Card>
  )
}
