# Optional Windows build when Node cannot start esbuild over a pipe.
# Same locked packages. The ordinary build remains: npm run build --prefix frontend
$ErrorActionPreference='Stop'
Push-Location (Join-Path $PSScriptRoot 'frontend')
try {
$jsx=Get-ChildItem ./src -Filter "*.jsx" -File | ForEach-Object { $_.FullName }
& .\node_modules\@esbuild\win32-x64\esbuild.exe @jsx --jsx=automatic --format=esm --outdir=.precompiled
if ($LASTEXITCODE -ne 0) { throw 'JSX compilation failed' }
@'
import {build} from 'vite'
import config from './vite.config.js'
import {readFile} from 'node:fs/promises'
import {basename} from 'node:path'
const jsx = {name:'precompiled-jsx',enforce:'pre',transform(code,id) { if(id.includes('node_modules/') && code.includes('process.env.NODE_ENV')) return code.replaceAll('process.env.NODE_ENV','"production"') },load(id) { if (id.endsWith('.jsx')) return readFile('.precompiled/'+basename(id,'.jsx')+'.js','utf8') }}
await build({...config,configFile:false,resolve:{preserveSymlinks:true},esbuild:false,plugins:[jsx,config.plugins[1]],build:{...config.build,target:'esnext',cssMinify:'lightningcss',minify:false}})
'@ | node.exe --input-type=module
if ($LASTEXITCODE -ne 0) { throw 'Vite production build failed' }
} finally { Pop-Location }
