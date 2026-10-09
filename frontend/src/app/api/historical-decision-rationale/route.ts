import { NextRequest, NextResponse } from "next/server";

import { getHistoricalDecisionRationale } from "@/lib/api";

export async function GET(request: NextRequest) {
  const announcementDate =
    request.nextUrl.searchParams.get("announcement_date");

  if (!announcementDate || !/^\d{4}-\d{2}-\d{2}$/.test(announcementDate)) {
    return NextResponse.json(
      {
        detail: "A valid announcement_date is required.",
      },
      {
        status: 400,
      },
    );
  }

  try {
    const rationale = await getHistoricalDecisionRationale(announcementDate);

    if (rationale === null) {
      return NextResponse.json(
        {
          detail: "No stored historical RBA rationale is available.",
        },
        {
          status: 404,
        },
      );
    }

    return NextResponse.json(rationale);
  } catch {
    return NextResponse.json(
      {
        detail: "Historical RBA rationale is temporarily unavailable.",
      },
      {
        status: 502,
      },
    );
  }
}
