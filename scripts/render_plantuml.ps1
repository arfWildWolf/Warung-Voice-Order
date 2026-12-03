param(
    [string]$PlantUmlJar = $env:PLANTUML_JAR
)

$ErrorActionPreference = "Stop"

$repositoryRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$sourceDirectory = Join-Path $repositoryRoot "docs\assets\puml"
$outputDirectory = Join-Path $repositoryRoot "docs\assets\diagrams"
$sourceFiles = Get-ChildItem -Path $sourceDirectory -Filter "*.puml" -File

if ($sourceFiles.Count -eq 0) {
    throw "No PlantUML source files found in $sourceDirectory."
}

New-Item -ItemType Directory -Force -Path $outputDirectory | Out-Null
$plantUmlCommand = Get-Command plantuml -ErrorAction SilentlyContinue

if ($plantUmlCommand) {
    & $plantUmlCommand.Source -tpng -o $outputDirectory @($sourceFiles.FullName)
    if ($LASTEXITCODE -ne 0) {
        throw "PlantUML failed with exit code $LASTEXITCODE."
    }
}
else {
    if (-not (Get-Command java -ErrorAction SilentlyContinue)) {
        throw "Java is required. Install Java or provide a PlantUML command."
    }

    if (-not $PlantUmlJar) {
        $PlantUmlJar = Join-Path $env:TEMP "plantuml-1.2023.13.jar"
    }
    if (-not (Test-Path -LiteralPath $PlantUmlJar -PathType Leaf)) {
        $PlantUmlJarDirectory = Split-Path -Parent $PlantUmlJar
        if ($PlantUmlJarDirectory) {
            New-Item -ItemType Directory -Force -Path $PlantUmlJarDirectory | Out-Null
        }
        $downloadUrl = "https://repo.maven.apache.org/maven2/net/sourceforge/plantuml/plantuml/1.2023.13/plantuml-1.2023.13.jar"
        Invoke-WebRequest -Uri $downloadUrl -OutFile $PlantUmlJar
    }

    Push-Location $sourceDirectory
    try {
        & java -jar $PlantUmlJar -tpng -o $outputDirectory @($sourceFiles.Name)
        if ($LASTEXITCODE -ne 0) {
            throw "PlantUML failed with exit code $LASTEXITCODE."
        }
    }
    finally {
        Pop-Location
    }
}

foreach ($sourceFile in $sourceFiles) {
    $diagramPath = Join-Path $outputDirectory ($sourceFile.BaseName + ".png")
    if (-not (Test-Path -LiteralPath $diagramPath -PathType Leaf)) {
        throw "Expected rendered diagram was not created: $diagramPath"
    }
    Write-Output "Rendered $($sourceFile.Name) to $diagramPath"
}
