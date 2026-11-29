# GitLab: repositories, issues, merge requests, CI environments and releases

Checked on 2026-11-28: the deployments call against docs.gitlab.com. The other calls were not re-checked that day, and `glab` was not installed in the authoring session. Confirm each call against your instance's API help before you rely on it.

## Route

`glab auth status` shows the sign-in. Then make one small read: `glab api --method GET 'projects/<group>%2F<project>'`. In an API path, write the project as its full path with `/` encoded as `%2F`. Add `--paginate` to read every page.

Every API call below carries `--method GET`. Keep it, and put each parameter in the address. With `-f`, `-F` or `--field`, the same command sends a `POST`, which can write.

## Delivery

| Kind | Read |
|---|---|
| Environments | `glab api --method GET 'projects/<id>/environments'`. Each has a `name` and a `tier`: `production`, `staging`, `testing`, `development` or `other`. |
| Deployments | `glab api --method GET --paginate 'projects/<id>/deployments?environment=<name>&status=success&order_by=finished_at&finished_after=<start>&per_page=100'` |
| Releases | `glab api --method GET --paginate 'projects/<id>/releases'`. Each has `tag_name` and `released_at`. |

- The date filters have rules. `finished_after` and `finished_before` need `order_by=finished_at`, `status=success`, or both, and cannot be mixed with `updated_after`. `updated_after` needs `order_by=updated_at`.
- Production is `Verified` when the environment's `tier` is `production`.
- Each deployment names its `deployable` job, the `user` who started it and the commit. A manual job has `when: manual` in the pipeline file.
- Checks on merge requests are pipelines with `source=merge_request_event`: `glab api --method GET --paginate 'projects/<id>/pipelines?source=merge_request_event&updated_after=<start>'`. The project setting "Pipelines must succeed" is what blocks a merge.

## Work tracking

- Closed issues: `glab api --method GET --paginate 'projects/<id>/issues?state=closed&updated_after=<start>&per_page=100'`, then keep those whose `closed_at` is in range. For a group, use `groups/<id>/issues`.
- GitLab gives an issue no development-done date. Use the merge time of the last merge request related to it: `glab api --method GET 'projects/<id>/issues/<iid>/related_merge_requests'`. If it has none, use `closed_at`.
- An issue whose merge request merged in the window counts even while it is still open and waiting for testing. Find these from the merged merge requests: `glab api --method GET 'projects/<id>/merge_requests/<iid>/closes_issues'`.
- If the team marks testing with scoped labels such as `workflow::in review`, the label events date each move: `projects/<id>/issues/<iid>/resource_label_events`. State events (closed, reopened) are in `resource_state_events`.
- What this cannot catch: an open issue with no related merge request and no workflow label. Say so in `gaps`.
- Type comes from `issue_type` (`issue`, `incident`, `task`) and from labels such as `bug` and `feature`. Estimates are in `weight` where the plan has it, or in `time_stats`.
- Credit `assignees`, not `closed_by`.

## Code

- Prefer Git: a full bare clone and `code_stats.py`.
- Merge requests: `glab api --method GET --paginate 'projects/<id>/merge_requests?state=merged&target_branch=<branch>&updated_after=<start>&per_page=100'`, then keep those whose `merged_at` is in range. Each has `author`, `created_at`, `merged_at`, `source_branch`, `target_branch`, `merge_commit_sha` and `squash_commit_sha`.
- Approvals: `glab api --method GET 'projects/<id>/merge_requests/<iid>/approvals'` lists `approved_by`. `approvedByOther` is true when it holds someone other than the author.
- For a squash merge, check who the squash commit's author is. If it is not the merge request author, use `--credit` with `squash_commit_sha`.
- A merge request whose source and target are both counted branches is a branch-to-branch merge. If it was squashed, pass its `squash_commit_sha` to `--skip-commit`.
- GitLab project and group access tokens commit as robot users. The script leaves out names such as `project_123_bot`.
