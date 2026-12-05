/**
 * 由当日高低价表推导条件单。每只股票最多 4 行，都只填成交价，触发价留空：
 * 定价条件单1（卖出）：成交价 = today_high − 预测高价日变动中位数 / 2；
 * 定价条件单2（卖出）：成交价 = 条件单1 进位到分后的成交价 + 预测高价日变动中位数；
 * 买入定价单1：成交价 = 买二 + 预测高价日变动中位数 / 2；
 * 买入定价单2：成交价 = 买二 − 预测高价日变动中位数 / 2。
 * 价格先算再四舍五入到分。某一档所需价格缺失时跳过该行。
 */

export const CONDITIONAL_ORDER_HEADERS = ['股票名称', '条件类型', '成交价', '触发价'] as const

export type ConditionalOrderKind =
  | '定价条件单1'
  | '定价条件单2'
  | '买入定价单1'
  | '买入定价单2'

export interface ConditionalOrderRow {
  股票名称: string
  条件类型: ConditionalOrderKind
  成交价: string
  触发价: string
}

export interface ConditionalOrdersBuild {
  ready: boolean
  orders: ConditionalOrderRow[]
  missingMedian: boolean
  missingHigh: boolean
  missingBuy2: boolean
}

function normHeader(h: unknown): string {
  return String(h ?? '')
    .trim()
    .replace(/\s/g, '')
    .toLowerCase()
}

function colIndex(headers: string[], name: string): number {
  const target = normHeader(name)
  return headers.findIndex((h) => normHeader(h) === target)
}

/** 报价转为分；「1.21 (2.50%)」只取前面的元。无效返回 null。 */
function centsOf(cell: unknown): number | null {
  const raw = String(cell ?? '').trim()
  if (!raw) return null
  const n = parseFloat(raw)
  if (!Number.isFinite(n)) return null
  return Math.round(n * 100)
}

function centsText(cents: number): string {
  const sign = cents < 0 ? '-' : ''
  const amount = Math.abs(cents)
  return `${sign}${Math.floor(amount / 100)}.${String(amount % 100).padStart(2, '0')}`
}

/** anchor ± median/2，半分进一位（与 Python ROUND_HALF_UP 一致）。价格以分计。 */
function offsetHalfMedian(anchorCents: number, medianCents: number, sign: 1 | -1): number {
  const doubled = anchorCents * 2 + sign * medianCents
  if (doubled % 2 === 0) return doubled / 2
  const towardZero = Math.trunc(doubled / 2)
  return doubled > 0 ? towardZero + 1 : towardZero - 1
}

export function buildConditionalOrders(
  headers: string[],
  rows: Array<Array<string | number | null | undefined>>,
): ConditionalOrdersBuild {
  const idx = {
    name: colIndex(headers, 'stock_name'),
    high: colIndex(headers, 'today_high'),
    median: colIndex(headers, '预测高价日变动中位数'),
    buy2: colIndex(headers, '买二'),
  }
  if (idx.name < 0) {
    return { ready: false, orders: [], missingMedian: false, missingHigh: false, missingBuy2: false }
  }

  const orders: ConditionalOrderRow[] = []
  const missingMedian = idx.median < 0
  const missingHigh = idx.high < 0
  const missingBuy2 = idx.buy2 < 0

  for (const row of rows) {
    const name = String(row[idx.name] ?? '').trim()
    if (!name) continue
    const high = idx.high >= 0 ? centsOf(row[idx.high]) : null
    const median = idx.median >= 0 ? centsOf(row[idx.median]) : null
    const buy2 = idx.buy2 >= 0 ? centsOf(row[idx.buy2]) : null

    const push = (kind: ConditionalOrderKind, execute: string) => {
      orders.push({ 股票名称: name, 条件类型: kind, 成交价: execute, 触发价: '' })
    }

    if (high != null && median != null) {
      const sell1 = offsetHalfMedian(high, median, -1)
      push('定价条件单1', centsText(sell1))
      push('定价条件单2', centsText(sell1 + median))
    }
    if (buy2 != null && median != null) {
      push('买入定价单1', centsText(offsetHalfMedian(buy2, median, 1)))
      push('买入定价单2', centsText(offsetHalfMedian(buy2, median, -1)))
    }
  }

  return { ready: true, orders, missingMedian, missingHigh, missingBuy2 }
}

export function conditionalOrdersToCopyText(orders: ConditionalOrderRow[]): string {
  const lines = [CONDITIONAL_ORDER_HEADERS.join('\t')]
  for (const row of orders) {
    lines.push(CONDITIONAL_ORDER_HEADERS.map((h) => row[h]).join('\t'))
  }
  return lines.join('\n')
}

export function conditionalOrdersToCsv(orders: ConditionalOrderRow[]): string {
  const escape = (cell: string) => {
    if (/[",\n\r]/.test(cell)) return `"${cell.replace(/"/g, '""')}"`
    return cell
  }
  const lines = [
    CONDITIONAL_ORDER_HEADERS.map((h) => escape(h)).join(','),
    ...orders.map((row) => CONDITIONAL_ORDER_HEADERS.map((h) => escape(row[h])).join(',')),
  ]
  return lines.join('\n')
}
