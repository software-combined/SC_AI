# Node mechanics

Check the node's type, `typeVersion`, resource, operation and mode. Verify
dependent options against the target version. An installed node catalogue,
the running server and the client can differ.

## Choose the right item

In an expression field, `{{ $json.email }}` reads the current input. In
workflow JSON the parameter is `"={{ $json.email }}"`. Check the actual
Webhook output for `body`, `headers`, `query` and `params`. Raw body mode
can change the shape. Never treat the presence of a header as authentication.

In JavaScript, use plain code without expression braces. In **Run Once for
Each Item**, `$('Get Contact').item.json.email` follows the current item's
link. In **Run Once for All Items**, use the input index to trace each link.
This single-input example preserves binary data and links for later nodes.

```javascript
return $input.all().map((item, i) => ({
  ...item,
  json: { ...item.json, email: $('Get Contact').itemMatching(i).json.email },
  pairedItem: { item: i },
}))
```

Use `.first()` only for a deliberate shared value. After filtering or sorting,
keep each original input index. If a join has multiple possible matches,
use a unique business key and handle missing or duplicate matches explicitly.
Test with two distinct items in reverse order and a missing match.

Native Python only provides `_items` in all-items mode and `_item` in
each-item mode. It cannot look up another node directly. Join the contact
data by key first. With the linked address supplied as `contactEmail`, use

```python
return [
    {**item, "json": {**item["json"], "email": item["json"]["contactEmail"]},
     "pairedItem": {"item": i}}
    for i, item in enumerate(_items)
]
```

Each-item mode returns one item. Check the runner's module allowlist before
using imports. Default to JavaScript for shared packages. Keep Code nodes
pure. Use credentialled app, HTTP Request or file nodes for input and output.

## Check the graph

- Test an empty result. A branch with zero items can end silently. **Always
  Output Data** can instead send an empty item to a writer. **Execute Once**
  can discard all but the first input. Guard required values before effects.
- For IF, Switch and Merge, trace the source output array slot and the
  target input `index` separately. Check all branches, including fallbacks.
  When renaming a node, update connections and expression references.
- A Merge by position needs proven order and cardinality. Verify that the
  recipient gets the right file, including binary field, size and type.
  Prefer private uploads over making an attachment public.
- For Model Context Protocol (MCP) tools, check the available schema first.
  With n8n-mcp, look up `nodes-base.httpRequest` with `get_node`. The saved
  graph uses `n8n-nodes-base.httpRequest`. For `validate_node`, pass its
  parameters as `config` and choose the runtime profile where supported.
  Use `validate_workflow` on the whole generated graph. Keep sensitive
  inputs inside an authorised validation boundary.

See n8n's [Code node](https://docs.n8n.io/code/code-node/),
[linked item lookup](https://docs.n8n.io/code/cookbook/builtin/itemmatching/)
and [output linking](https://docs.n8n.io/data/data-mapping/data-item-linking/item-linking-code-node/) guides.
