------------------------------
--- WINDOWS AND WORKSPACES ---
------------------------------

-- eDP-1 (ল্যাপটপ স্ক্রিন): Workspaces 1-3
for i = 1, 3 do
        hl.workspace_rule({
                workspace = i,
                monitor = "eDP-1",
                persistent = true,
                default = (i == 1),
        })
end

-- DP-1 (এক্সটার্নাল মনিটর): Workspaces 4-6
for i = 4, 6 do
        hl.workspace_rule({
                workspace = i,
                monitor = "DP-1",
                persistent = true,
                default = (i == 4),
        })
end
