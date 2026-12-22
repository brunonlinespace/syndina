"""Declarative Syndina workspace; no engine-owned main window."""
def describe_workspace():
    from felina_fetcher.engine_api import (ActionSpec, MenuSpec, SourceSpec, FieldSpec,
        ConfigurationSpec, ReviewSpec, PreviewSpec, StatusSpec, WorkspaceSpec)
    from .workspace import SyndinaController
    from .feed_engine import MAX_ENTRIES, MAX_TIMEOUT
    actions = (
        ActionSpec("choose_folder_action", "Choose Download Folder…", "choose_folder", "Ctrl+Shift+O"),
        ActionSpec("open_folder_action", "Open Download Folder", "open_folder", "Ctrl+O"),
        ActionSpec("export_json", "Export JSON…", "export_feed", arguments=("json",)),
        ActionSpec("export_csv", "Export CSV…", "export_feed", arguments=("csv",)),
        ActionSpec("export_xml", "Save Original Feed XML…", "export_feed", arguments=("xml",)),
        ActionSpec("filter_action", "Filter Results", "focus_filter", "Ctrl+F"),
        ActionSpec("fetch_action", "Fetch Feed", "start_fetch", "F5"),
        ActionSpec("download_action", "Download Selected", "start_download"),
        ActionSpec("stop_action", "Stop", "stop", "Shift+F5", additional_shortcuts=("Esc",)),
        ActionSpec("manage_action", "Manage Providers…", "manage_providers"),
        ActionSpec("open_entry_action", "Open Selected Entry", "open_selected_entry"),
    )
    tree = dict(extended_selection=True, flat_tree=True, alternating_rows=True, all_columns_focus=True)
    return WorkspaceSpec(
        "syndina", SyndinaController,
        SourceSpec("Feed URL:", "https://example.org/feed.xml", "url_edit",
                   on_submit="start_fetch", selector_key="provider", selector_label="Provider:",
                   selector_action="manage_action", selector_activated="provider_selected",
                   selector_submit="provider_typed", text_changed_callback="update_controls"),
        ConfigurationSpec("FEED", (
            FieldSpec("limit", "Entry limit", "integer", minimum=0, maximum=MAX_ENTRIES,
                      tooltip="Maximum number of entries to display; 0 retains only feed metadata."),
            FieldSpec("timeout", "HTTP timeout", "integer", minimum=1, maximum=MAX_TIMEOUT, suffix=" s"),
        ), destination_label="Download folder:", destination_edit_key="folder", clear_action="",
           export_menu="feed_exports_menu", export_label="Export Feed", auxiliary_heading="FEED EXPORT"),
        (
            ReviewSpec("entries", "Entries", "tree", "entries", columns=("Title","Published","Duration","Enclosures","Link"),
                       widths=(280,), preview=PreviewSpec("summary", "Select an entry to review its metadata.",
                           "entry_details", plain_text=True, maximum_blocks=20000, stretch_factors=(3,1)),
                       selection_callback="update_controls", double_click_callback="open_entry", **tree),
            ReviewSpec("enclosures", "Enclosures", "tree", "enclosures", columns=("Entry","Type","Size","URL"),
                       widths=(280,), selection_callback="update_controls", **tree),
            ReviewSpec("downloads", "Downloads", "tree", "download_table", columns=("File","Size","Source URL"),
                       widths=(280,), double_click_callback="open_download", **tree),
            ReviewSpec("errors", "Errors", "log", "error_log"),
            ReviewSpec("activity", "Activity", "log", "activity_log"),
        ), actions,
        MenuSpec("&File", ("choose_folder_action", "open_folder_action", None,
            MenuSpec("Export Feed", ("export_json","export_csv","export_xml"), "feed_exports_menu"))),
        MenuSpec("&Fetch", ("fetch_action","download_action","stop_action",None,"manage_action","open_entry_action")),
        (StatusSpec("download_count","Downloaded Files: 0"), StatusSpec("error_count","Errors: 0")),
        start_action="fetch_action", default_review="entries", secondary_actions=("download_action",),
        review_heading_key="feed_heading", review_heading_text="No feed fetched",
        review_search_key="search", review_search_placeholder="Filter entries, enclosures or downloads…",
        review_search_callback="filter_rows", review_changed_callback="update_controls",
        view_entries=("filter_action",), progress_text_visible=True,
    )


def fetch_command(args):
    from .cli import main
    return main(args)
