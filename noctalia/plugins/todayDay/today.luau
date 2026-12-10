-- Stylish Weekday Name Desktop Widget for Noctalia v5

local cachedDay = ""

local function readFallbackDay()
	local ok, dayStr = pcall(function()
		return os.date("%A")
	end)
	if ok and type(dayStr) == "string" and dayStr ~= "" then
		cachedDay = dayStr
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
	if cachedDay == "" then
		readFallbackDay()
	end

	local selectedFont = tostring(noctalia.getConfig("fontFamily") or "Anurati")
	local customFont = noctalia.string.trim(tostring(noctalia.getConfig("customFont") or ""))
	local activeFont = (selectedFont == "custom" and customFont ~= "") and customFont or selectedFont
	if activeFont == "" or activeFont == "custom" then
		activeFont = "Anurati"
	end

	local color = tostring(noctalia.getConfig("color") or "#FFFFFF")
	local spaced = noctalia.getConfig("spacedLetters") ~= false
	local uppercase = noctalia.getConfig("uppercase") ~= false

	local rawDay = cachedDay ~= "" and cachedDay or "Today"
	local dayText = formatText(rawDay, uppercase, spaced)

	desktopWidget.render(ui.fillLabel({
		text = dayText,
		fontFamily = activeFont,
		color = color,
		textAlign = "center",
	}))
end

function update()
	draw()
	noctalia.runAsync("date '+%A'", function(result)
		if result and result.exitCode == 0 and type(result.stdout) == "string" then
			local out = noctalia.string.trim(result.stdout)
			if out ~= "" then
				cachedDay = out
				draw()
			end
		end
	end)
end

function onConfigChanged()
	draw()
end
