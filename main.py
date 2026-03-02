import discord
from discord.ext import commands
import logging
from dotenv import load_dotenv
import os
import tomllib
from discord.ext import commands, tasks
import random
import json
import re
import datetime

load_dotenv()
token = os.getenv('DISCORD_TOKEN')

handler = logging.FileHandler(filename='discord.log', encoding='utf-8', mode='w')
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

with open("config.toml", "rb") as f:
    config = tomllib.load(f)

bot = commands.Bot(command_prefix=config['bot']['prefix'], intents=intents)

# @tasks.loop(minutes=10)
# async def update_stats():
#     for guild in bot.guilds:
#         total_members = guild.member_count
#         bots = sum(1 for m in guild.members if m.bot)
#         users = total_members - bots
#         boosts = guild.premium_subscription_count
        
#         channels = config.get('channels', {})
        
#         m_chan = guild.get_channel(channels.get('members'))
#         if m_chan and m_chan.name != f"members: {total_members}":
#             try: await m_chan.edit(name=f"members: {total_members}")
#             except: pass
            
#         u_chan = guild.get_channel(channels.get('users'))
#         if u_chan and u_chan.name != f"users: {users}":
#             try: await u_chan.edit(name=f"users: {users}")
#             except: pass
            
#         b_chan = guild.get_channel(channels.get('bots'))
#         if b_chan and b_chan.name != f"bots: {bots}":
#             try: await b_chan.edit(name=f"bots: {bots}")
#             except: pass
            
#         boost_chan = guild.get_channel(channels.get('boosts'))
#         if boost_chan and boost_chan.name != f"boosts: {boosts}":
#             try: await boost_chan.edit(name=f"boosts: {boosts}")
#             except: pass

# @update_stats.before_loop
# async def before_update_stats():
#     await bot.wait_until_ready()

# on ready
@bot.event
async def on_ready():
    print(f'Logged in as {bot.user} (ID: {bot.user.id})')
    try:
        synced = await bot.tree.sync()
        bot.app_commands_cache = {cmd.name: cmd for cmd in synced}
        print(f"Synced {len(synced)} command(s)")
    except Exception as e:
        print(f"Failed to sync commands: {e}")
        bot.app_commands_cache = {}
    # if not update_stats.is_running():
    #     update_stats.start()



# ------------- EVENT LOGGING HELPERS -------------

async def log_to_channel(guild, channel_config_key, embed):
    channel_id = config.get('channels', {}).get(channel_config_key)
    if not channel_id:
        return
    channel = guild.get_channel(channel_id)
    if channel:
        try:
            await channel.send(embed=embed)
        except discord.Forbidden:
            pass



# ------------- MEMBER EVENTS -------------

@bot.event
async def on_member_join(member):
    # Welcome message
    channel = bot.get_channel(config['channels'].get('welcome'))
    if channel:
        await channel.send(f'Welcome {member.mention} to the server!')
    try:
        await member.send(f'Welcome to the server {member.mention}!')
    except discord.Forbidden:
        print(f"Could not DM {member.mention}")
        
    # Logging
    embed = discord.Embed(title="Member Joined", description=f"{member.mention} ({member.name})", color=discord.Color.green())
    embed.add_field(name="Account Created", value=f"<t:{int(member.created_at.timestamp())}:R>")
    embed.set_thumbnail(url=member.display_avatar.url if member.display_avatar else discord.Embed.Empty)
    embed.set_footer(text=f"ID: {member.id}")
    await log_to_channel(member.guild, 'member_log', embed)

@bot.event
async def on_member_remove(member):
    # Leave message
    channel = bot.get_channel(config['channels'].get('welcome'))
    if channel:
        await channel.send(f'{member.mention} has left the server!')
        
    # Logging
    embed = discord.Embed(title="Member Left / Kicked", description=f"{member.mention} ({member.name})", color=discord.Color.red())
    if member.joined_at:
        embed.add_field(name="Joined Server", value=f"<t:{int(member.joined_at.timestamp())}:R>")
    embed.set_footer(text=f"ID: {member.id}")
    await log_to_channel(member.guild, 'member_log', embed)

@bot.event
async def on_member_update(before, after):
    # Boosts
    if before.premium_since != after.premium_since:
        channel = bot.get_channel(config['channels'].get('welcome'))
        if channel and after.premium_since:
            await channel.send(f'{after.mention} has boosted the server!')
            
    # Role Updates Logging
    if before.roles != after.roles:
        added_roles = [r for r in after.roles if r not in before.roles]
        removed_roles = [r for r in before.roles if r not in after.roles]
        
        if added_roles or removed_roles:
            embed = discord.Embed(title="Member Roles Updated", description=f"{after.mention}", color=discord.Color.blue())
            if added_roles:
                embed.add_field(name="Added", value=", ".join([r.mention for r in added_roles]), inline=False)
            if removed_roles:
                embed.add_field(name="Removed", value=", ".join([r.mention for r in removed_roles]), inline=False)
            await log_to_channel(after.guild, 'member_log', embed)
            
    # Timeout Logging
    if before.timed_out_until != after.timed_out_until:
        if after.is_timed_out():
            embed = discord.Embed(title="Member Timed Out", description=f"{after.mention} was timed out.", color=discord.Color.orange())
            embed.add_field(name="Until", value=f"<t:{int(after.timed_out_until.timestamp())}:F>")
            await log_to_channel(after.guild, 'member_log', embed)
        elif before.is_timed_out() and not after.is_timed_out():
            embed = discord.Embed(title="Member Timeout Removed", description=f"{after.mention}'s timeout was removed.", color=discord.Color.green())
            await log_to_channel(after.guild, 'member_log', embed)

@bot.event
async def on_member_ban(guild, user):
    embed = discord.Embed(title="Member Banned", description=f"{user.mention} ({user.name})", color=discord.Color.dark_red())
    embed.set_footer(text=f"ID: {user.id}")
    await log_to_channel(guild, 'member_log', embed)

@bot.event
async def on_member_unban(guild, user):
    embed = discord.Embed(title="Member Unbanned", description=f"{user.mention} ({user.name})", color=discord.Color.green())
    embed.set_footer(text=f"ID: {user.id}")
    await log_to_channel(guild, 'member_log', embed)



# ------------- SERVER EVENTS -------------

@bot.event
async def on_guild_channel_create(channel):
    embed = discord.Embed(title="Channel Created", description=f"{channel.mention} ({channel.name})", color=discord.Color.green())
    embed.add_field(name="Type", value=str(channel.type).capitalize())
    await log_to_channel(channel.guild, 'server_log', embed)

@bot.event
async def on_guild_channel_delete(channel):
    embed = discord.Embed(title="Channel Deleted", description=f"#{channel.name}", color=discord.Color.red())
    embed.add_field(name="Type", value=str(channel.type).capitalize())
    await log_to_channel(channel.guild, 'server_log', embed)

@bot.event
async def on_guild_channel_update(before, after):
    # Ignore the auto-updating stat channels
    monitored_channels = config.get('channels', {})
    stat_channel_ids = [
        monitored_channels.get('members'),
        monitored_channels.get('users'),
        monitored_channels.get('bots'),
        monitored_channels.get('boosts')
    ]
    if after.id in stat_channel_ids:
        return
        
    changes = []
    if before.name != after.name:
        changes.append(f"**Name:** `{before.name}` ➔ `{after.name}`")
    if getattr(before, 'topic', None) != getattr(after, 'topic', None):
        changes.append("**Topic updated**")
        
    if changes:
        embed = discord.Embed(title="Channel Updated", description=after.mention, color=discord.Color.blue())
        embed.add_field(name="Changes", value="\n".join(changes))
        await log_to_channel(after.guild, 'server_log', embed)

@bot.event
async def on_guild_role_create(role):
    embed = discord.Embed(title="Role Created", description=f"{role.mention} ({role.name})", color=discord.Color.green())
    await log_to_channel(role.guild, 'server_log', embed)

@bot.event
async def on_guild_role_delete(role):
    embed = discord.Embed(title="Role Deleted", description=f"@{role.name}", color=discord.Color.red())
    await log_to_channel(role.guild, 'server_log', embed)

@bot.event
async def on_guild_role_update(before, after):
    changes = []
    if before.name != after.name:
        changes.append(f"**Name:** `{before.name}` ➔ `{after.name}`")
    if before.color != after.color:
        changes.append(f"**Color:** `{before.color}` ➔ `{after.color}`")
    if before.permissions != after.permissions:
        changes.append("**Permissions updated**")
        
    if changes:
        embed = discord.Embed(title="Role Updated", description=after.mention, color=discord.Color.blue())
        embed.add_field(name="Changes", value="\n".join(changes))
        await log_to_channel(after.guild, 'server_log', embed)

@bot.event
async def on_guild_update(before, after):
    changes = []
    if before.name != after.name:
        changes.append(f"**Name:** `{before.name}` ➔ `{after.name}`")
    if before.icon != after.icon:
        changes.append("**Icon updated**")
    if before.banner != after.banner:
        changes.append("**Banner updated**")
        
    if changes:
        embed = discord.Embed(title="Server Updated", color=discord.Color.blue())
        embed.add_field(name="Changes", value="\n".join(changes))
        await log_to_channel(after, 'server_log', embed)

@bot.event
async def on_guild_emojis_update(guild, before, after):
    added = [e for e in after if e not in before]
    removed = [e for e in before if e not in after]
    updated = [e for e in after for b in before if e.id == b.id and e.name != b.name]
    
    if added:
        embed = discord.Embed(title="Emoji Added", description=", ".join([str(e) for e in added]), color=discord.Color.green())
        await log_to_channel(guild, 'server_log', embed)
    if removed:
        embed = discord.Embed(title="Emoji Removed", description=", ".join([f"`:{e.name}:`" for e in removed]), color=discord.Color.red())
        await log_to_channel(guild, 'server_log', embed)
    if updated:
        embed = discord.Embed(title="Emoji Updated", description=", ".join([str(e) for e in updated]), color=discord.Color.blue())
        await log_to_channel(guild, 'server_log', embed)



# LEVELLING HELPERS

def load_levels():
    try:
        with open('levels.json', 'r') as f:
            content = f.read()
            if not content:
                return {}
            return json.loads(content)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def save_levels(users):
    with open('levels.json', 'w') as f:
        json.dump(users, f, indent=4)

def update_xp(users, user, xp_amount):
    user_id = str(user.id)
    if user_id not in users:
        users[user_id] = {'xp': 0, 'level': 1}
    
    users[user_id]['xp'] += xp_amount
    current_level = users[user_id]['level']
    required_xp = current_level * 100
    
    if users[user_id]['xp'] >= required_xp:
        users[user_id]['level'] += 1
        return True
    return False



# WARNING HELPERS

def load_warns():
    try:
        with open('warns.json', 'r') as f:
            content = f.read()
            if not content:
                return {}
            return json.loads(content)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}

def save_warns(warns):
    with open('warns.json', 'w') as f:
        json.dump(warns, f, indent=4)

def check_admin(user):
    admin_id_or_role = config['etc'].get('admin_role')
    if user.id == admin_id_or_role:
        return True
    if hasattr(user, "roles"):
        role = discord.utils.get(user.roles, id=admin_id_or_role)
        if role:
            return True
    return False



@bot.event
async def on_message(message):
    if message.author == bot.user or message.author.bot:
        return

    if config['settings'].get('remove_swears', False) and message.content.lower() in config['etc'].get('badwords', []):
        await message.delete()
        await message.channel.send(f'{message.author.mention}, no bad words!')
        return

    # Add XP
    users = load_levels()
    xp_amount = random.randint(15, 25)
    leveled_up = update_xp(users, message.author, xp_amount)
    
    if leveled_up:
        new_level = users[str(message.author.id)]['level']
        await message.channel.send(f"Congratulations {message.author.mention}! You leveled up to **Level {new_level}**! 🎉")
        
    save_levels(users)
    await bot.process_commands(message)



# FUN COMMANDS

@bot.tree.command(name="rank", description="Check a user's rank")
async def rank(interaction: discord.Interaction, member: discord.Member = None):
    member = member or interaction.user
    users = load_levels()
    user_id = str(member.id)
    
    if user_id in users:
        xp = users[user_id]['xp']
        level = users[user_id]['level']
        required_xp = level * 100
        await interaction.response.send_message(f"**{member.display_name}** is Level **{level}** with **{xp}/{required_xp} XP**.")
    else:
        await interaction.response.send_message(f"**{member.display_name}** hasn't earned any XP yet.")

@bot.tree.command(name="leaderboard", description="View the server's top 10 users")
async def leaderboard(interaction: discord.Interaction):
    users = load_levels()
    if not users:
        await interaction.response.send_message("The leaderboard is currently empty.")
        return

    sorted_users = sorted(users.items(), key=lambda x: x[1]['xp'], reverse=True)
    leaderboard_message = "**Leaderboard:**\n"
    for i, (user_id, data) in enumerate(sorted_users[:10], 1):
        user = bot.get_user(int(user_id))
        name = user.display_name if user else f"User {user_id}"
        leaderboard_message += f"{i}. **{name}** - Level **{data['level']}** with **{data['xp']} XP**\n"
    await interaction.response.send_message(leaderboard_message)

class ResetConfirmView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=60)

    @discord.ui.button(label="Confirm Reset", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):
        save_levels({})
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(content="✅ Ranks have been reset.", view=self)

    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(content="❌ Reset cancelled.", view=self)

@bot.tree.command(name="reset_ranks", description="Reset everyone's rank (Admin only)")
async def reset_ranks(interaction: discord.Interaction):
    if not check_admin(interaction.user):
        await interaction.response.send_message("You are not authorized to use this command.", ephemeral=True)
        return
    
    view = ResetConfirmView()
    await interaction.response.send_message("⚠️ Are you sure you want to reset all ranks? This action cannot be undone.", view=view, ephemeral=True)

@bot.tree.command(name="ping", description="Check the bot's latency")
async def ping(interaction: discord.Interaction):
    latency = round(bot.latency * 1000)
    await interaction.response.send_message(f"Pong! Latency is {latency}ms.")

@bot.tree.command(name="help", description="Get help with a specific command or list all commands")
async def help_command(interaction: discord.Interaction, command_name: str = None):
    cached_commands = getattr(bot, 'app_commands_cache', None)
    
    if cached_commands:
        commands = list(cached_commands.values())
        help_cmd_mention = cached_commands.get("help", next(iter(commands))).mention if commands else '`/help`'
    else:
        commands = bot.tree.get_commands()
        help_cmd_mention = '`/help`'
    
    if not command_name:
        embed = discord.Embed(title="Available Commands", description=f"Use {help_cmd_mention} `<command_name>` for more info on a specific command.", color=discord.Color.blue())
        for cmd in commands:
            mention_str = getattr(cmd, 'mention', f"/{cmd.name}")
            embed.add_field(name=mention_str, value=cmd.description or "No description provided.", inline=False)
        await interaction.response.send_message(embed=embed)
        return
    
    cmd_name_clean = command_name.lstrip("/")
    for cmd in commands:
        if cmd.name.lower() == cmd_name_clean.lower():
            mention_str = getattr(cmd, 'mention', f"/{cmd.name}")
            embed = discord.Embed(title=f"Help: {mention_str}", description=cmd.description or "No description provided.", color=discord.Color.green())
            await interaction.response.send_message(embed=embed)
            return
    await interaction.response.send_message(f"Command `{command_name}` not found.", ephemeral=True)

@bot.tree.command(name="info", description="Get info on the server, a user, a channel, a role, an emoji, or a sticker")
async def info(interaction: discord.Interaction, target: str = None):
    guild = interaction.guild
    if not target:
        bots = sum(1 for m in guild.members if m.bot)
        users = guild.member_count - bots
        server_invite = config.get('etc', {}).get('server_invite', '')
        
        embed = discord.Embed(title=f"Server Info: {guild.name}", description=guild.description or "No description set.", color=discord.Color.blue())
        if guild.owner:
            embed.add_field(name="Owner", value=guild.owner.mention)
        embed.add_field(name="ID", value=guild.id)
        embed.add_field(name="Created", value=f"<t:{int(guild.created_at.timestamp())}:R>")
        embed.add_field(name="Members", value=guild.member_count)
        embed.add_field(name="Users", value=users)
        embed.add_field(name="Bots", value=bots)
        embed.add_field(name="Boosts", value=guild.premium_subscription_count)
        embed.add_field(name="Text Channels", value=len(guild.text_channels))
        embed.add_field(name="Voice Channels", value=len(guild.voice_channels))
        embed.add_field(name="Roles", value=len(guild.roles))
        embed.add_field(name="Emojis", value=len(guild.emojis))
        embed.add_field(name="Stickers", value=len(guild.stickers))
        
        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)
        if guild.banner:
            embed.set_image(url=guild.banner.url)
            
        content = f"**Server Invite:** {server_invite}" if server_invite else ""
        await interaction.response.send_message(content=content, embed=embed)
        return

    # check emoji
    emoji_match = re.match(r'<a?:[a-zA-Z0-9_]+:(\d+)>', target)
    if emoji_match:
        emoji_id = int(emoji_match.group(1))
        emoji = bot.get_emoji(emoji_id)
        if emoji:
            embed = discord.Embed(title=f"Emoji Info: {emoji.name}", color=discord.Color.blue())
            embed.set_thumbnail(url=emoji.url)
            embed.add_field(name="ID", value=emoji.id)
            embed.add_field(name="Created", value=f"<t:{int(emoji.created_at.timestamp())}:R>")
            if emoji.user:
                embed.add_field(name="Author", value=emoji.user.mention)
            embed.add_field(name="Animated", value=emoji.animated)
            await interaction.response.send_message(embed=embed)
            return

    # check channel (by mention, id, or string name - prioritizing VC)
    channel_match = re.match(r'<#(\d+)>', target)
    channel_id = int(channel_match.group(1)) if channel_match else None
    if not channel_id and target.isdigit():
        channel_id = int(target)
        
    channel = None
    if channel_id:
        channel = guild.get_channel(channel_id)
    else:
        for c in guild.voice_channels:
            if c.name.lower() == target.lower():
                channel = c
                break
        if not channel:
            for c in guild.text_channels + guild.categories:
                if c.name.lower() == target.lower():
                    channel = c
                    break

    if channel:
        await interaction.response.defer()
        embed = discord.Embed(title=f"Channel Info: {channel.name}", color=discord.Color.blue())
        embed.add_field(name="ID", value=channel.id)
        embed.add_field(name="Created", value=f"<t:{int(channel.created_at.timestamp())}:R>")
        embed.add_field(name="Type", value=str(channel.type).capitalize())
        
        if getattr(channel, 'category', None):
            embed.add_field(name="Category", value=channel.category.name)
        if hasattr(channel, 'is_nsfw'):
            embed.add_field(name="NSFW", value=channel.is_nsfw())
        if getattr(channel, 'owner', None):
            embed.add_field(name="Author", value=channel.owner.mention)
            
        pinned_count = "N/A"
        if type(channel) in [discord.TextChannel, discord.Thread]:
            try:
                pins = [message async for message in channel.pins()]
                pinned_count = len(pins)
            except discord.Forbidden:
                pinned_count = "Missing Perms"
            except Exception:
                pass
                
        if pinned_count != "N/A":
            embed.add_field(name="Pinned Messages", value=pinned_count)
            
        await interaction.followup.send(embed=embed)
        return

    # check role
    role_match = re.match(r'<@&(\d+)>', target)
    role_id = int(role_match.group(1)) if role_match else None
    if not role_id and target.isdigit():
        role_id = int(target)
        
    role = None
    if role_id:
        role = guild.get_role(role_id)
    else:
        for r in guild.roles:
            if r.name.lower() == target.lower():
                role = r
                break

    if role:
        embed = discord.Embed(title=f"Role Info: {role.name}", color=role.color)
        embed.add_field(name="ID", value=role.id)
        embed.add_field(name="Created", value=f"<t:{int(role.created_at.timestamp())}:R>")
        embed.add_field(name="Color", value=str(role.color))
        embed.add_field(name="Members", value=len(role.members))
        
        perms_list = [perm[0].replace('_', ' ').title() for perm in role.permissions if perm[1]]
        perms_str = ", ".join(perms_list[:10]) + ("..." if len(perms_list) > 10 else "")
        embed.add_field(name="Permissions", value=perms_str or "None", inline=False)
        
        await interaction.response.send_message(embed=embed)
        return

    # check user
    user_match = re.match(r'<@!?(\d+)>', target)
    user_id = int(user_match.group(1)) if user_match else None
    if not user_id and target.isdigit():
        user_id = int(target)
        
    if user_id:
        try:
            user = guild.get_member(user_id) or await bot.fetch_user(user_id)
            if user:
                embed = discord.Embed(title=f"User Info: {user.display_name}", color=discord.Color.blue())
                embed.add_field(name="Username", value=user.name)
                embed.add_field(name="ID", value=user.id)
                embed.add_field(name="Mention", value=user.mention)
                embed.add_field(name="Created", value=f"<t:{int(user.created_at.timestamp())}:R>")
                if isinstance(user, discord.Member) and user.joined_at:
                    embed.add_field(name="Joined Server", value=f"<t:{int(user.joined_at.timestamp())}:R>")
                    roles = [r.mention for r in user.roles if r != guild.default_role]
                    if roles:
                        embed.add_field(name="Roles", value=" ".join(roles[:15]) + ("..." if len(roles) > 15 else ""), inline=False)
                
                if user.display_avatar:
                    embed.set_thumbnail(url=user.display_avatar.url)
                
                fetched_user = await bot.fetch_user(user.id)
                if fetched_user.banner:
                    embed.set_image(url=fetched_user.banner.url)
                    
                await interaction.response.send_message(embed=embed)
                return
        except discord.NotFound:
            pass

    # check sticker (by name)
    for sticker in guild.stickers:
        if sticker.name.lower() == target.lower():
            embed = discord.Embed(title=f"Sticker Info: {sticker.name}", color=discord.Color.blue())
            embed.add_field(name="ID", value=sticker.id)
            embed.add_field(name="Created", value=f"<t:{int(sticker.created_at.timestamp())}:R>")
            if sticker.user:
                embed.add_field(name="Author", value=sticker.user.mention)
            embed.set_image(url=sticker.url)
            if sticker.description:
                embed.add_field(name="Description", value=sticker.description, inline=False)
            
            await interaction.response.send_message(embed=embed)
            return

    await interaction.response.send_message(f"Could not find any info for `{target}`. Make sure you are using a valid ID, mention, or name.", ephemeral=True)

@bot.tree.command(name="say", description="Make the bot say a message")
async def say(interaction: discord.Interaction, message: str):
    await interaction.response.send_message(message)

@bot.tree.command(name="simonsays", description="Make the bot say a message in a specific channel (Admin only)")
async def simonsays(interaction: discord.Interaction, channel: discord.TextChannel, message: str):
    if not check_admin(interaction.user):
        await interaction.response.send_message("You are not authorized to use this command.", ephemeral=True)
        return
        
    await interaction.response.send_message(f"Message sent to {channel.mention}!", ephemeral=True)
    await channel.send(message)



# MODERATION COMMANDS

@bot.tree.command(name="warn", description="Warn a user (Admin only)")
async def warn(interaction: discord.Interaction, member: discord.Member, reason: str = "No reason provided."):
    if not check_admin(interaction.user):
        await interaction.response.send_message("You are not authorized to use this command.", ephemeral=True)
        return

    warns = load_warns()
    user_id = str(member.id)
    if user_id not in warns:
        warns[user_id] = []
    
    warns[user_id].append({"reason": reason, "moderator": interaction.user.id, "timestamp": datetime.datetime.now().isoformat()})
    save_warns(warns)
    
    warn_count = len(warns[user_id])
    action_taken = f"They have been warned. (Total warns: {warn_count})"
    
    try:
        if warn_count == 3:
            await member.timeout(datetime.timedelta(hours=6), reason="3 Warnings Reached")
            action_taken = f"They have been warned and **timed out for 6 hours**. (Total warns: {warn_count})"
        elif warn_count == 4:
            await member.timeout(datetime.timedelta(days=1), reason="4 Warnings Reached")
            action_taken = f"They have been warned and **timed out for 1 day**. (Total warns: {warn_count})"
        elif warn_count == 5:
            await member.ban(reason="5 Warnings Reached (1 Week Ban)")
            action_taken = f"They have been warned and **banned** (1 week ban threshold). (Total warns: {warn_count})"
        elif warn_count >= 6:
            await member.ban(reason="6+ Warnings Reached (Permanent Ban)")
            action_taken = f"They have been warned and **permanently banned**. (Total warns: {warn_count})"
    except discord.Forbidden:
        action_taken += "\n*(Failed to apply automatic timeout/ban due to missing permissions or role hierarchy issues)*"
        
    embed = discord.Embed(title="User Warned", description=f"{member.mention} was warned by {interaction.user.mention}", color=discord.Color.red())
    embed.add_field(name="Reason", value=reason, inline=False)
    embed.set_footer(text=action_taken)
    
    await interaction.response.send_message(embed=embed)
    try:
        await member.send(f"You have been warned in **{interaction.guild.name}** for: {reason}\nYou now have {warn_count} warning(s).")
    except discord.Forbidden:
        pass

@bot.tree.command(name="warns", description="Check warnings for a user")
async def check_warns(interaction: discord.Interaction, member: discord.Member):
    warns = load_warns()
    user_id = str(member.id)
    
    if user_id not in warns or not warns[user_id]:
        await interaction.response.send_message(f"**{member.display_name}** has no warnings.", ephemeral=True)
        return
        
    user_warns = warns[user_id]
    embed = discord.Embed(title=f"Warnings for {member.display_name}", description=f"Total warnings: {len(user_warns)}", color=discord.Color.orange())
    
    if member.avata:
        pass
    embed.set_thumbnail(url=member.display_avatar.url if member.display_avatar else discord.Embed.Empty)
    
    for i, w in enumerate(user_warns[-10:], 1): # show last 10
        mod_mention = f"<@{w['moderator']}>"
        embed.add_field(name=f"Warning {i}", value=f"Reason: {w['reason']}\nModerator: {mod_mention}", inline=False)
        
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="warnlist", description="List all users with warnings")
async def warnlist(interaction: discord.Interaction):
    warns = load_warns()
    if not warns:
        await interaction.response.send_message("There are currently no users with warnings.")
        return
        
    embed = discord.Embed(title="Server Warnings List", color=discord.Color.red())
    valid_users = 0
    
    for user_id, user_warns in warns.items():
        if len(user_warns) > 0:
            valid_users += 1
            if valid_users <= 25: # Embed limits
                user = interaction.guild.get_member(int(user_id))
                name = user.display_name if user else f"User ID: {user_id}"
                embed.add_field(name=name, value=f"{len(user_warns)} warnings", inline=True)
                
    if valid_users == 0:
        await interaction.response.send_message("There are currently no users with warnings.")
        return
        
    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="banlist", description="List all banned users")
async def banlist(interaction: discord.Interaction):
    try:
        bans = [entry async for entry in interaction.guild.bans(limit=25)]
        if not bans:
            await interaction.response.send_message("There are no banned users.")
            return
            
        embed = discord.Embed(title="Banned Users", color=discord.Color.dark_red())
        for entry in bans:
            reason = entry.reason or "No reason provided"
            embed.add_field(name=f"{entry.user.name} (ID: {entry.user.id})", value=f"Reason: {reason}", inline=False)
            
        await interaction.response.send_message(embed=embed)
    except discord.Forbidden:
        await interaction.response.send_message("I don't have permission to view bans.")

@bot.tree.command(name="unban", description="Unban a user by their ID (Admin only)")
async def unban_command(interaction: discord.Interaction, user_id: str):
    if not check_admin(interaction.user):
        await interaction.response.send_message("You are not authorized to use this command.", ephemeral=True)
        return
        
    if not user_id.isdigit():
        await interaction.response.send_message("Please provide a valid numeric User ID.", ephemeral=True)
        return
        
    try:
        user = await bot.fetch_user(int(user_id))
        await interaction.guild.unban(user)
        await interaction.response.send_message(f"✅ Successfully unbanned **{user.name}**.")
    except discord.NotFound:
        await interaction.response.send_message("User not found or is not banned.", ephemeral=True)
    except discord.Forbidden:
        await interaction.response.send_message("I don't have permission to unban users.", ephemeral=True)

@bot.tree.command(name="untimeout", description="Remove a timeout from a user (Admin only)")
async def untimeout(interaction: discord.Interaction, member: discord.Member):
    if not check_admin(interaction.user):
        await interaction.response.send_message("You are not authorized to use this command.", ephemeral=True)
        return
        
    if not member.is_timed_out():
        await interaction.response.send_message(f"**{member.display_name}** is not timed out.", ephemeral=True)
        return
        
    try:
        await member.timeout(None, reason=f"Timeout removed by {interaction.user.name}")
        await interaction.response.send_message(f"✅ Removed timeout from **{member.display_name}**.")
    except discord.Forbidden:
        await interaction.response.send_message("I don't have permission to change this user's timeout status.", ephemeral=True)

@bot.tree.command(name="purge", description="Purge messages from a channel (Admin only)")
async def purge(interaction: discord.Interaction, amount: int):
    if not check_admin(interaction.user):
        await interaction.response.send_message("You are not authorized to use this command.", ephemeral=True)
        return
        
    if amount <= 0 or amount > 100:
        await interaction.response.send_message("Please provide a number between 1 and 100.", ephemeral=True)
        return
        
    await interaction.response.defer(ephemeral=True)
    try:
        deleted = await interaction.channel.purge(limit=amount)
        await interaction.followup.send(f"✅ Successfully purged {len(deleted)} messages.")
    except discord.Forbidden:
        await interaction.followup.send("I don't have permission to manage messages in this channel.")
    except discord.HTTPException:
        await interaction.followup.send("Failed to purge messages. Discord does not allow bulk-deleting messages older than 14 days.")

@bot.tree.command(name="lock", description="Lock a channel (Admin only)")
async def lock(interaction: discord.Interaction, channel: discord.TextChannel = None):
    if not check_admin(interaction.user):
        await interaction.response.send_message("You are not authorized to use this command.", ephemeral=True)
        return
        
    target_channel = channel or interaction.channel
    try:
        await target_channel.set_permissions(interaction.guild.default_role, send_messages=False)
        await interaction.response.send_message(f"🔒 {target_channel.mention} has been locked.")
    except discord.Forbidden:
        await interaction.response.send_message("I don't have permission to manage permissions in that channel.", ephemeral=True)

@bot.tree.command(name="unlock", description="Unlock a channel (Admin only)")
async def unlock(interaction: discord.Interaction, channel: discord.TextChannel = None):
    if not check_admin(interaction.user):
        await interaction.response.send_message("You are not authorized to use this command.", ephemeral=True)
        return
        
    target_channel = channel or interaction.channel
    try:
        await target_channel.set_permissions(interaction.guild.default_role, send_messages=None)
        await interaction.response.send_message(f"🔓 {target_channel.mention} has been unlocked.")
    except discord.Forbidden:
        await interaction.response.send_message("I don't have permission to manage permissions in that channel.", ephemeral=True)

@bot.tree.command(name="lock_all", description="Lock all text channels (Admin only)")
async def lock_all(interaction: discord.Interaction):
    if not check_admin(interaction.user):
        await interaction.response.send_message("You are not authorized to use this command.", ephemeral=True)
        return
        
    await interaction.response.defer()
    locked = 0
    for channel in interaction.guild.text_channels:
        try:
            await channel.set_permissions(interaction.guild.default_role, send_messages=False)
            locked += 1
        except discord.Forbidden:
            pass
    await interaction.followup.send(f"🔒 Locked {locked} text channels.")

@bot.tree.command(name="unlock_all", description="Unlock all text channels (Admin only)")
async def unlock_all(interaction: discord.Interaction):
    if not check_admin(interaction.user):
        await interaction.response.send_message("You are not authorized to use this command.", ephemeral=True)
        return
        
    await interaction.response.defer()
    unlocked = 0
    for channel in interaction.guild.text_channels:
        try:
            await channel.set_permissions(interaction.guild.default_role, send_messages=None)
            unlocked += 1
        except discord.Forbidden:
            pass
    await interaction.followup.send(f"🔓 Unlocked {unlocked} text channels.")



# STARBOARD HANDLER

@bot.event
async def on_raw_reaction_add(payload):
    if str(payload.emoji) != '⭐':
        return

    threshold = config['settings'].get('starboard_threshold', 5)
    
    channel = bot.get_channel(payload.channel_id)
    message = await channel.fetch_message(payload.message_id)

    # Count stars
    star_reaction = discord.utils.get(message.reactions, emoji='⭐')
    if not star_reaction or star_reaction.count < threshold:
        return

    starboard_channel_id = config['channels'].get('starboard')
    if not starboard_channel_id:
        return

    starboard_channel = bot.get_channel(starboard_channel_id)
    if not starboard_channel or starboard_channel.id == channel.id:
        return

    # Check if we already starboarded this message (update star count if so)
    async for msg in starboard_channel.history(limit=50):
        if msg.author == bot.user and msg.embeds:
            embed = msg.embeds[0]
            if embed.footer.text and str(message.id) in embed.footer.text:
                await msg.edit(content=f"⭐ **{star_reaction.count}** {channel.mention}")
                return

    # Create new starboard message, color is random
    embed = discord.Embed(description=message.content, color=random.randint(0, 0xffffff))
    
    # Use fallback profile picture if user doesn't have an avatar
    avatar_url = message.author.display_avatar.url if message.author.display_avatar else discord.Embed.Empty
    embed.set_author(name=message.author.display_name, icon_url=avatar_url)
    
    if message.attachments:
        embed.set_image(url=message.attachments[0].url)
    
    embed.add_field(name="Original", value=f"[Jump to message]({message.jump_url})")
    embed.set_footer(text=f"Message ID: {message.id}")
    embed.timestamp = message.created_at
    
    await starboard_channel.send(content=f"⭐ **{star_reaction.count}** {channel.mention}", embed=embed)



bot.run(token, log_handler=handler, log_level=logging.DEBUG)