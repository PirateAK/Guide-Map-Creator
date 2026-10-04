import React from "react";
import { Accordion, AccordionContent, AccordionItem, AccordionTrigger } from "./ui/accordion";
import { Map as MapIcon, Route as RouteIcon, BookOpen, QrCode, Globe, DatabaseZap, LifeBuoy, BarChart3 } from "lucide-react";
import { APP_VERSION } from "../lib/version";

const S = ({ children }) => <p className="text-sm text-slate-600 leading-relaxed">{children}</p>;
const Steps = ({ items }) => (
  <ol className="list-decimal pl-5 space-y-1 text-sm text-slate-600">{items.map((s, i) => <li key={i}>{s}</li>)}</ol>
);
const B = ({ children }) => <span className="font-semibold text-slate-800">{children}</span>;

export default function HelpPanel() {
  return (
    <div className="mx-auto max-w-3xl space-y-5" data-testid="help-panel">
      <div>
        <h2 className="font-heading text-2xl font-extrabold text-slate-900">Help & Workflow Guide</h2>
        <p className="text-sm text-slate-500">Everything from dropping your first pin to selling sponsor placements. App version v{APP_VERSION}.</p>
      </div>
      <Accordion type="multiple" defaultValue={["start"]} className="space-y-2">
        <AccordionItem value="start" className="rounded-lg border border-slate-200 bg-white px-4">
          <AccordionTrigger className="text-sm font-bold text-slate-800" data-testid="help-quickstart"><span className="flex items-center gap-2"><MapIcon size={15} className="text-blue-600" /> Quick start — from pins to a printed guide</span></AccordionTrigger>
          <AccordionContent className="space-y-2 pb-4">
            <Steps items={[
              <>Open the <B>Area Map</B> tab — the explorer map is your home base. Pan/zoom anywhere in the USA.</>,
              <>Drop pins: a <B>Center pin</B> for an area map, or <B>Start + End pins</B> for a road strip map, then use the buttons under the map to build.</>,
              <>Add markers, tweak layers and theme in the left panel, then <B>Save Project</B>.</>,
              <>Switch to <B>Guide Book</B>, create a book, add covers, text pages, your saved maps, and photos.</>,
              <>Export as <B>Digital PDF</B> (reading) or <B>Print-ready</B> (hand to a printer).</>,
            ]} />
          </AccordionContent>
        </AccordionItem>

        <AccordionItem value="strip" className="rounded-lg border border-slate-200 bg-white px-4">
          <AccordionTrigger className="text-sm font-bold text-slate-800"><span className="flex items-center gap-2"><RouteIcon size={15} className="text-emerald-600" /> Strip maps & pins</span></AccordionTrigger>
          <AccordionContent className="space-y-2 pb-4">
            <S>Strip maps turn a road into a subway-style diagram with mile markers, intersections, streams and your custom markers.</S>
            <Steps items={[
              <>Fastest way: drop <B>Start</B> (and optionally <B>End</B>) pins on the explorer map and hit <B>Send Start/End to Strip Map</B> — the road under the pin is detected and the map builds automatically, clipped between your pins.</>,
              <>The green <B>Start pin</B> and red <B>End pin</B> appear right on the strip and in the PDF.</>,
              <>Or type a region + road name manually and hit <B>Build Map</B>.</>,
              <>The <B>eraser button</B> next to "Demo: AK-7" clears everything for a fresh strip.</>,
            ]} />
          </AccordionContent>
        </AccordionItem>

        <AccordionItem value="book" className="rounded-lg border border-slate-200 bg-white px-4">
          <AccordionTrigger className="text-sm font-bold text-slate-800"><span className="flex items-center gap-2"><BookOpen size={15} className="text-amber-600" /> Guide book composer</span></AccordionTrigger>
          <AccordionContent className="space-y-2 pb-4">
            <Steps items={[
              <>Pages can be <B>Text & Images</B>, <B>Map</B> (one of your saved projects), <B>Sponsor Index</B> (auto-collects every sponsor QR), or the <B>Back Cover</B>.</>,
              <>On text/cover pages: add text (with the <B>bullet-list</B> toggle), images, <B>map captures</B> from the explorer, lines, arrows, circles and squares.</>,
              <>Drag anything into place. <B>Right-click an element to duplicate it.</B> Click to select, then recolor, resize, rotate or delete from the toolbar.</>,
              <>Capture scenery for pages: on the Area Map tab, frame the view and hit <B>Capture View for Guide Book</B> — insert it later via "Map capture".</>,
            ]} />
          </AccordionContent>
        </AccordionItem>

        <AccordionItem value="qr" className="rounded-lg border border-slate-200 bg-white px-4">
          <AccordionTrigger className="text-sm font-bold text-slate-800" data-testid="help-qr"><span className="flex items-center gap-2"><QrCode size={15} className="text-violet-600" /> QR codes — your guide & paid sponsor ads</span></AccordionTrigger>
          <AccordionContent className="space-y-3 pb-4">
            <S><B>Your guide's QR (the stamp):</B> in the book panel, enter a link in "QR code stamp", pick which pages get it (front/back/map pages) and a corner. Use the <B>"Use my published guide link"</B> button to wire it straight to this book's public page.</S>
            <S><B>Sponsor QRs (sell these!):</B> on any page hit <B>Add QR</B>, paste the business's website, add a caption like "Scan for Joe's Diner — 2 blocks ahead", pick a <B>brand color</B> (too-light colors auto-darken so codes stay scannable), and place as many as you like — a silent ad that only speaks when scanned.</S>
            <S><B>Each QR code goes to its own link.</B> Different books, different sponsors, different destinations — nothing gets mixed up.</S>
          </AccordionContent>
        </AccordionItem>

        <AccordionItem value="tracking" className="rounded-lg border border-slate-200 bg-white px-4">
          <AccordionTrigger className="text-sm font-bold text-slate-800"><span className="flex items-center gap-2"><BarChart3 size={15} className="text-blue-600" /> Scan tracking & sponsor reports</span></AccordionTrigger>
          <AccordionContent className="space-y-2 pb-4">
            <Steps items={[
              <>When adding a sponsor QR, tick <B>Track scans</B> — scans route through your counter before reaching the sponsor's site.</>,
              <><B>QR scan stats</B> (Guide Book panel) shows every tracked code with totals and last-scan time.</>,
              <>The <B>download icon</B> on each row produces a one-page <B>Sponsor Scan Report</B> PDF — totals, last 30/7 days, first/last scan, and pricing-notes lines. Hand it to the sponsor at renewal time.</>,
            ]} />
            <S>Tracking only counts real scans once the app is <B>deployed online</B> — printed codes need a live server to call home to.</S>
          </AccordionContent>
        </AccordionItem>

        <AccordionItem value="publish" className="rounded-lg border border-slate-200 bg-white px-4">
          <AccordionTrigger className="text-sm font-bold text-slate-800" data-testid="help-publish"><span className="flex items-center gap-2"><Globe size={15} className="text-blue-600" /> Publishing a guide online</span></AccordionTrigger>
          <AccordionContent className="space-y-2 pb-4">
            <Steps items={[
              <><B>Sign in</B> (top-right) with email/password or Google.</>,
              <>Open a finished book and hit <B>Publish online</B> — add a short description readers will see.</>,
              <>You get a unique public link like <B>/guide/ab12cd34ef</B> — anyone opening it on a phone sees your cover, description and a Read/Download PDF button.</>,
              <>Back in the QR stamp section, hit <B>"Use my published guide link"</B> so the printed QR opens that page.</>,
              <>Track it all under your account menu → <B>My published guides</B> (views & downloads per guide). Update or unpublish anytime.</>,
            ]} />
          </AccordionContent>
        </AccordionItem>

        <AccordionItem value="offline" className="rounded-lg border border-slate-200 bg-white px-4">
          <AccordionTrigger className="text-sm font-bold text-slate-800"><span className="flex items-center gap-2"><DatabaseZap size={15} className="text-slate-600" /> Offline data & thumb-drive demos</span></AccordionTrigger>
          <AccordionContent className="space-y-2 pb-4">
            <Steps items={[
              <>On the <B>Offline Data</B> tab, pre-load a region (roads, trails, water, POIs — elevation optional). Big downloads can pause/resume.</>,
              <>The desktop build is two files: <B>GuideMapCreator.exe</B> + <B>guide_map_creator.db</B> (created next to the exe, holds everything). Copy both to a thumb drive and it runs anywhere.</>,
              <>Pre-load your demo town the night before — maps then build instantly with zero internet.</>,
            ]} />
          </AccordionContent>
        </AccordionItem>

        <AccordionItem value="trouble" className="rounded-lg border border-slate-200 bg-white px-4">
          <AccordionTrigger className="text-sm font-bold text-slate-800"><span className="flex items-center gap-2"><LifeBuoy size={15} className="text-red-500" /> Troubleshooting</span></AccordionTrigger>
          <AccordionContent className="space-y-2 pb-4">
            <S><B>"Overpass API unavailable" / slow builds:</B> the free OpenStreetMap servers get busy. Wait a minute and hit Build again — successful results are cached, so retries get faster.</S>
            <S><B>Old version after an update:</B> click the <B>v{APP_VERSION}</B> badge in the header — if App and Engine versions differ, pull the latest code and re-run build_desktop.bat.</S>
            <S><B>QR scans not counting:</B> tracking needs the deployed (online) app — the thumb-drive exe can't receive scans from the wild.</S>
          </AccordionContent>
        </AccordionItem>
      </Accordion>
    </div>
  );
}
