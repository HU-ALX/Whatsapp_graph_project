# WhatsApp Graphs

## Explanation of the project

This project converts raw WhatsApp chat exports into normalized CSV files and creates Plotly graphs for a school data-analysis and data-visualisation project. The code is organized as a small UV-managed Python package with reusable helpers, typed graph modules, and a Streamlit dashboard for creating annotations.

**Student name: Alex Hurd**  
**Student number: 1910489**  

The project folders are:

```text
whatsapp_graphs_project/
├── raw data/       # place raw WhatsApp exports here
├── data/           # converted CSV files are written here
├── annotations/    # reusable annotation JSON files
├── outputs/        # generated graph HTML files
├── exports/        # dashboard-exported annotated graph HTML files
├── src/            # Python package code
└── tests/          # helper tests
```

## Requirements

Install [UV](https://docs.astral.sh/uv/) first.

Because this project uses `wa-analyzer`, Python 3.12 is required.

## Setup

```bash
uv sync --dev
```

If you already created the environment from an older version of this project, reinstall WA-analyzer so UV replaces the PyPI wheel with the GitHub dependency:

```powershell
uv sync --dev --reinstall-package wa-analyzer
```

Activate the virtual environment:

```bash
source .venv/bin/activate
```

On Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

You can also skip activation and prefix commands with `uv run`.

## Convert raw WhatsApp exports

The project delegates conversion to the external `wa-analyzer` package only. WA-analyzer exposes an `analyzer` command and uses a `config.toml` with `raw`, `processed`, `input`, and `datetime_format` fields. This project creates that temporary config for each raw file automatically, runs WA-analyzer, then copies the generated CSV into `data/` with a predictable name.

The dependency is installed directly from the WA-analyzer GitHub repository instead of the older PyPI wheel, because the GitHub version handles iOS continuation lines correctly.

Place raw WhatsApp exports in `raw data/`, then run one of these commands.

For Android exports:

```powershell
whatsapp-graphs convert --device android
```

For iPhone/iOS exports:

```powershell
whatsapp-graphs convert --device ios
```

Without activating the virtual environment:

```powershell
uv run whatsapp-graphs convert --device android
```

The converter reads from `raw data/` and writes CSVs to `data/` by default. Output filenames are based on the raw filenames:

```text
raw data/my-chat.txt       -> data/my-chat.csv
raw data/family-chat.zip   -> data/family-chat.csv
raw data/group-export.txt  -> data/group-export.csv
```

If your raw export uses another timestamp format, pass it explicitly:

```powershell
whatsapp-graphs convert --device ios --datetime-format "%d/%m/%Y, %H:%M:%S"
```

If converted files already exist and you want to replace them:

```powershell
whatsapp-graphs convert --device android --overwrite
```

To drop system authors or unwanted authors during conversion:

```powershell
whatsapp-graphs convert --device android --drop-author "Messages and calls are end-to-end encrypted"
```

## Streamlined graph workflow

The main workflow is now interactive and generic. The graph modules do not depend on specific CSV filenames.

Run:

```powershell
whatsapp-graphs create
```

The command asks you to choose:

1. a dataset from `data/`
2. a graph type from the discovered plot modules
3. an optional annotation file from `annotations/`

If you choose `Generate without annotation`, the graph is generated without annotations.

**Warning: Only use annotations if they fit with the graph, depending on the annotation type, if it is not compatible with the graph this can generate errors. To generate an annotation for a new graph, use the dashboard.**

**Note: Each script for generating a visualisation also contains specific parameters for the plot type. If these parameters require adjustment for a new graph, go to `src/plots/` and adjust the corrosponding config class, which is present near the top of the script.**

The graph is saved as a timestamped HTML file in `outputs/`, for example:

```text
outputs/media_usage_over_time_20260505-181542.html
```

To create and immediately open the generated graph:

```powershell
whatsapp-graphs create --show
```

Without activating the environment:

```powershell
uv run whatsapp-graphs create
```

## Show a generated graph

Open a menu of generated graphs from `outputs/`:

```powershell
whatsapp-graphs show
```

Open the newest generated graph:

```powershell
whatsapp-graphs show --latest
```

Open a specific output file:

```powershell
whatsapp-graphs show --file outputs\media_usage_over_time_20260505-181542.html
```

## CSV requirements

Each normalized CSV must contain:

- `timestamp`
- `author`
- `message`

The `create` command lists every `.csv` file in `data/`, so filenames can be anything descriptive.

## Annotations

Chart annotations are JSON files in the `annotations/` folder. The graph modules call the generic helper in `whatsapp_graphs.core.annotations`, so annotation text and marker positions are not hard-coded in the plot scripts.

A simple annotation file looks like this:

```json
{
  "annotations": [
    {
      "x": "2022-07-01",
      "y": 0.85,
      "yref": "paper",
      "font_size": 10,
      "text": "<span style='color:#e45756'><b>Important moment</b></span><br>Short explanation."
    }
  ],
  "shapes": [
    {
      "type": "line",
      "x0": "2022-07-01",
      "x1": "2022-07-01",
      "y0": 0,
      "y1": 0.85,
      "xref": "x",
      "yref": "paper",
      "line": {"color": "#e45756", "width": 1}
    }
  ]
}
```

For the streamlined workflow, annotation selection happens inside:

```powershell
whatsapp-graphs create
```

For advanced/manual usage, you can still pass annotation flags to `run`:

```powershell
whatsapp-graphs run media-usage-over-time --csv-file data\my-chat.csv --annotation-file annotations\media_usage_over_time.json
whatsapp-graphs run media-usage-over-time --csv-file data\my-chat.csv --no-annotation
```


## Annotation dashboard

The dashboard is an optional helper for creating annotation JSON files without editing JSON by hand.
It does not change the existing graph scripts. It opens generated HTML graphs from `outputs/`, writes
new annotation files to `annotations/`, and can export the currently annotated graph to `exports/`.

Start it with:

```powershell
whatsapp-graphs dashboard
```

Without activating the virtual environment:

```powershell
uv run whatsapp-graphs dashboard
```

The dashboard lets you:

1. open an existing generated graph from `outputs/`;
2. add line shapes;
3. add text annotations;
4. move the line or text by changing x/y values before adding it;
5. enter HTML hex colours such as `#e45756`;
6. make text bold;
7. review every created line/text item in a small created-items list;
8. delete created line/text items before exporting;
9. export the result as a named JSON annotation file in `annotations/`;
10. export the currently annotated graph as an HTML file in `exports/`.

The add-line and add-text forms intentionally do not contain preset annotation values. Fill in the
coordinates, width/font size, text, and HTML colours yourself.

Keep the coordinate system simple:

- Use `xref = x` for normal graph x-axis values, such as dates or categories.
- Use `yref = y` for normal graph y-axis values.
- Use `xref = paper` or `yref = paper` for relative positions from `0` to `1` across the plot area.

After exporting an annotation file, use it in the normal create workflow:

```powershell
whatsapp-graphs create
```

Then select the exported annotation file when the menu asks for an annotation.

To customize the dashboard folders:

```powershell
whatsapp-graphs dashboard --outputs-dir outputs --annotations-dir annotations --exports-dir exports
```

## Advanced usage

List available graph types:

```bash
whatsapp-graphs list
```

Generate one graph with explicit flags:

```bash
whatsapp-graphs run participation-by-year --csv-file data/my-chat.csv
```

Generate every graph against one explicitly selected dataset:

```bash
whatsapp-graphs run all --csv-file data/my-chat.csv --continue-on-error
```

Open the graph interactively as well:

```bash
whatsapp-graphs run media-usage-over-time --csv-file data/my-chat.csv --show
```

Without activating the environment, prefix commands with `uv run`:

```bash
uv run whatsapp-graphs list
uv run whatsapp-graphs create
uv run whatsapp-graphs show --latest
uv run whatsapp-graphs dashboard
```

## Quality checks

```bash
uv run ruff check .
uv run ruff format .
uv run mypy src
uv run pytest
```
