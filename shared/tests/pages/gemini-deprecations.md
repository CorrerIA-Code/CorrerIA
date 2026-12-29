# Gemini deprecations

## Gemini models {#gemini-models}

<table>
<thead>
<tr>
<th>
Model
</th>
<th>
Release date
</th>
<th>
Shutdown date
</th>
<th>
Recommended replacement
</th>
</tr>
</thead>
<tbody>
<tr>
<th>
`gemini-helium`
</th>
<th>
December 18, 2026
</th>
<th>
No shutdown date announced
</th>
<th></th>
</tr>
<tr>
<td>
`gemini-3.7-flash`
</td>
<td>
August 13, 2026
</td>
<td>
N/A
</td>
<td>
`gemini-3.8-flash` (`gemini-3.7-flash` is no longer available in Google AI Studio; the endpoint is not shutting down and automatically routes API requests to `gemini-3.8-flash`)
</td>
</tr>
<tr>
<td>
`gemini-3.1-flash-lite`
</td>
<td>
May 7, 2026
</td>
<td>
May 7, 2027
</td>
<td>
`gemini-3.5-flash-lite`
</td>
</tr>
<tr>
<th>
`gemini-2.5-pro`
</th>
<th>
June 17, 2025
</th>
<th>
December 1, 2026
</th>
<th>
`gemini-3.8-flash` (`gemini-2.5-pro` is deprecated and is no longer available in Google AI Studio. Effective December 1, 2026, the endpoint automatically routes API requests to `gemini-3.8-flash`.)
</th>
</tr>
</tbody>
</table>

## Embedding models {#embedding-models}

<table>
<thead>
<tr>
<th>
Model
</th>
<th>
Release date
</th>
<th>
Shutdown date
</th>
<th>
Recommended replacement
</th>
</tr>
</thead>
<tbody>
<tr>
<th>
`gemini-embedding-2`
</th>
<th>
April 22, 2026
</th>
<th>
No shutdown date announced
</th>
<th></th>
</tr>
<tr>
<td>
`gemini-embedding-001`
</td>
<td>
July 14, 2025
</td>
<td>
May 14, 2028
</td>
<td>
`gemini-embedding-2`
</td>
</tr>
<tr>
<td>
`text-embedding-004`
</td>
<td>
April 9, 2024
</td>
<td>
January 14, 2026
</td>
<td>
`gemini-embedding-2`
</td>
</tr>
</tbody>
</table>

## Audio models {#audio-models}

<table>
<thead>
<tr>
<th>
Model
</th>
<th>
Release date
</th>
<th>
Shutdown date
</th>
<th>
Recommended replacement
</th>
</tr>
</thead>
<tbody>
<tr>
<th>
`gemini-transcribe-1`
</th>
<th>
December 10, 2026
</th>
<th>
No shutdown date announced
</th>
<th></th>
</tr>
<tr>
<td>
`gemini-3.5-transcribe`
</td>
<td>
August 2026
</td>
<td>
No shutdown date announced
</td>
<td>
`gemini-transcribe-1`
</td>
</tr>
</tbody>
</table>

## Managed agents {#managed-agents}

<table>
<thead>
<tr>
<th>
Model
</th>
<th>
Release date
</th>
<th>
Shutdown date
</th>
<th>
Recommended replacement
</th>
</tr>
</thead>
<tbody>
<tr>
<th>
`Agent.base_environment` (`v1beta`)
</th>
<th>
December 22, 2026
</th>
<th>
January 15, 2027
</th>
<th>
`Agent.environment` for single-user stateful agents, or
[Agent templates](/docs/custom-agents#agent-templates) for multi-user or
multi-tenant deployments. See
[Migrating from `base_environment`](/docs/custom-agents#migrating-from-base-environment).
</th>
</tr>
</tbody>
</table>
