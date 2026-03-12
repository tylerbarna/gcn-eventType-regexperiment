/*!
 * Copyright © 2023 United States Government as represented by the
 * Administrator of the National Aeronautics and Space Administration.
 * All Rights Reserved.
 *
 * SPDX-License-Identifier: Apache-2.0
 */

/**
 * A tuple of [pattern, eventType, normalizer] where:
 *   - pattern:    RegExp that identifies a known event type in a circular subject
 *   - eventType:  Short human-readable name for the event category (e.g. "GRB", "GW")
 *   - normalizer: Function that accepts a RegExpMatchArray and returns a canonical event ID
 */
type SubjectMatcher = [RegExp, string, (match: RegExpMatchArray) => string]

export const subjectMatchers: SubjectMatcher[] = [
  [
    /GRB[.\s_-]*(\d{6}(?:[a-z]|\.[0-9]+)?)/i,
    'GRB',
    ([, id]) => `GRB ${id.toUpperCase()}`,
  ],
  [
    /SGR[.\s_-]*Swift[.\s_-]*(J*\d{4}\.?\d*[+-]\d{4})/i,
    'SGR Swift',
    ([, id]) => `SGR Swift ${id.toUpperCase()}`,
  ],
  [
    /SGR[.\s_-]*(J*\d{4}\.?\d*[+-]\d{4})/i,
    'SGR',
    ([, id]) => `SGR ${id.toUpperCase()}`,
  ],
  [
    /IceCube[.\s_-]*Cascade[.\s_-]*(\d{6}[a-z])/i,
    'IceCube-Cascade',
    ([, id]) => `IceCube-Cascade ${id.toUpperCase()}`,
  ],
  [
    /IceCube[.\s_-]*(\d{6}[a-z])/i,
    'IceCube',
    ([, id]) => `IceCube-${id.toUpperCase()}`,
  ],
  [
    /ZTF[.\s_-]*(\d{2}[a-z]*)/i,
    'ZTF',
    ([, id]) => `ZTF${id.toLowerCase()}`,
  ],
  [
    /HAWC[.\s_-]*(\d{6}A)/i,
    'HAWC',
    ([, id]) => `HAWC-${id.toUpperCase()}`,
  ],
  [
    /((?:LIGO|Virgo|KAGRA)(?:[/-](?:LIGO|Virgo|KAGRA))*)[-_ \s]?(S|G|GW)(\d{5,}[a-z]*)/i,
    'GW',
    ([, instrument, flag, id]) => {
      const normalizedInstrument = instrument
        .toUpperCase()
        .replace('VIRGO', 'Virgo')
      return `${normalizedInstrument} ${flag.toUpperCase()}${id.toLowerCase()}`
    },
  ],
  [
    /ANTARES[.\s_-]*(\d{6}[a-z])/i,
    'ANTARES',
    ([, id]) => `ANTARES ${id}`.toUpperCase(),
  ],
  [
    /Baksan\sNeutrino\sObservatory\sAlert[.\s_-]*(\d{6}.\d{2})/i,
    'Baksan Neutrino Observatory Alert',
    ([, id]) => `Baksan Neutrino Observatory Alert ${id}`,
  ],
  [
    /EP[.\s_-]*(\d{6}[a-z])/i,
    'EP',
    ([, id]) => `EP${id.toLowerCase()}`,
  ],
  [
    /SN[.\s_-]*(\d{4}[a-z]*)/i,
    'SN',
    ([, id]) => `SN ${id.length === 5 ? id.toUpperCase() : id.toLowerCase()}`,
  ],
  [
    /GW[.\s_-]*(\d{6})/i,
    'GW',
    ([, id]) => `GW${id}`,
  ],
  [
    /FRB[.\s_-]*(\d{8}[a-z]|\d{6}[a-z]?)/i,
    'FRB',
    ([, id]) => `FRB ${id}`.toUpperCase(),
  ],
  [
    /sb[.\s_-]*(\d{8})/i,
    'sb',
    ([, id]) => `sb${id}`,
  ],
  [
    /XRF[.\s_-]*(\d{6}[a-z]?)/i,
    'XRF',
    ([, id]) => `XRF ${id.toUpperCase()}`,
  ],
  [
    /AT[.\s_-]*(\d{4}[a-z]*)/i,
    'AT',
    ([, id]) => `AT${id.toLowerCase()}`,
  ],
]

/**
 * Parse a canonical event ID from a GCN circular subject line.
 * Tries to match from the start of the string first; falls back to
 * a search anywhere in the string.
 *
 * @returns the normalised event ID (e.g. "GRB 210731A"), or undefined if
 *          no known event type was found.
 */
export function parseEventFromSubject(value: string): string | undefined {
  for (const [regexp, , normalize] of subjectMatchers) {
    const startsWithMatch = RegExp(`^${regexp.source}`, regexp.flags).exec(
      value
    )
    if (startsWithMatch) return normalize(startsWithMatch)
  }
  for (const [regexp, , normalize] of subjectMatchers) {
    const match = regexp.exec(value)
    if (match) return normalize(match)
  }
}

/**
 * Return the event-type label (e.g. "GRB", "GW") for a subject line,
 * or undefined if no known event type was detected.
 */
export function getEventTypeFromSubject(value: string): string | undefined {
  for (const [regexp, eventType] of subjectMatchers) {
    if (regexp.test(value)) return eventType
  }
}
