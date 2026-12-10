-- Customizable Day / Month / Year Desktop Widget for Noctalia v5

local ALLOWED_FORMATS: { [string]: string } = {
	["%d %B %Y"] = "%d %B %Y",
	["%d %b %Y"] = "%d %b %Y",
	["%d / %m / %Y"] = "%d / %m / %Y",
	["%B %d, %Y"] = "%B %d, %Y",
}

local cachedDate = ""
local cachedFormat = ""

local function resolveFormat(): string
	local fmt = tostring(noctalia.getConfig("dateFormat") or "%d %B %Y")
	return ALLOWED_FORMATS[fmt] or "%d %B %Y"
end

local function readFallbackDate(fmt: string)
	local ok, dateStr = pcall(function()
		return os.date(fmt)
	end)
	if ok and type(dateStr) == "string" and dateStr ~= "" then
		cachedDate = dateStr
		cachedFormat = fmt
	end
end

local function formatText(raw: string, uppercase: boolean, spaced: boolean): string
	local text = uppercase and string.upper(raw) or raw
	if not spaced then
		return text
	end
	local out = {}
	for i = 1, #text do
		table.insert(out, string.sub(text, i, i))
	end
	return table.concat(out, " ")
end

local function draw()
	local fmt = resolveFormat()
	if cachedDate == "" or cachedFormat ~= fmt then
		readFallbackDate(fmt)
	end

	local selectedFont = tostring(noctalia.getConfig("fontFamily") or "JetBrainsMono Nerd Font")
	local customFont = noctalia.string.trim(tostring(noctalia.getConfig("customFont") or ""))
	local activeFont = (selectedFont == "custom" and customFont ~= "") and customFont or selectedFont
	if activeFont == "" or activeFont == "custom" then
		activeFont = "JetBrainsMono Nerd Font"
	end

	local color = tostring(noctalia.getConfig("color") or "#FFFFFF")
	local uppercase = noctalia.getConfig("uppercase") ~= false
	local spaced = noctalia.getConfig("spacedLetters") == true

	local rawDate = cachedDate ~= "" and cachedDate or "Today"
	local dateText = formatText(rawDate, uppercase, spaced)

	desktopWidget.render(ui.fillLabel({
		text = dateText,
		fontFamily = activeFont,
		color = color,
		textAlign = "center",
	}))
end

local function refreshSystemDate()
	local fmt = resolveFormat()
	noctalia.runAsync("date '+" .. fmt .. "'", function(result)
		if result and result.exitCode == 0 and type(result.stdout) == "string" then
			local out = noctalia.string.trim(result.stdout)
			if out ~= "" then
				cachedDate = out
				cachedFormat = fmt
				draw()
			end
		end
	end)
end

function update()
	draw()
	refreshSystemDate()
end

function onConfigChanged()
	draw()
	refreshSystemDate()
end
