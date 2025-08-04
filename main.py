import discord
from discord.ext import commands
import os
import json
from datetime import datetime
import aiohttp
import asyncio

# Create bot instance with intents
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents)

# Simple user registration storage
def load_users():
    try:
        with open('users.json', 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        return {}

def save_users(users):
    with open('users.json', 'w') as f:
        json.dump(users, f, indent=2)

# Roblox API functions
async def get_roblox_user_info(username):
    """Get Roblox user info by username"""
    try:
        async with aiohttp.ClientSession() as session:
            # Get user ID from username
            url = f"https://users.roblox.com/v1/usernames/users"
            data = {
                "usernames": [username],
                "excludeBannedUsers": True
            }
            async with session.post(url, json=data) as response:
                if response.status == 200:
                    result = await response.json()
                    if result.get("data") and len(result["data"]) > 0:
                        user_data = result["data"][0]
                        user_id = user_data["id"]

                        # Get detailed user info
                        detail_url = f"https://users.roblox.com/v1/users/{user_id}"
                        async with session.get(detail_url) as detail_response:
                            if detail_response.status == 200:
                                detail_data = await detail_response.json()
                                return {
                                    "id": user_id,
                                    "username": detail_data.get("name"),
                                    "display_name": detail_data.get("displayName"),
                                    "description": detail_data.get("description", ""),
                                    "created": detail_data.get("created"),
                                    "is_banned": detail_data.get("isBanned", False)
                                }
                return None
    except Exception as e:
        print(f"Error getting Roblox user info: {e}")
        return None

@bot.event
async def on_ready():
    print(f'{bot.user} has connected to Discord!')
    try:
        synced = await bot.tree.sync()
        print(f"Synced {len(synced)} command(s)")
    except Exception as e:
        print(f"Failed to sync commands: {e}")

@bot.tree.command(name="hello", description="Say hello!")
async def hello(interaction: discord.Interaction):
    await interaction.response.send_message(f"¡Hola {interaction.user.mention}!")

@bot.tree.command(name="ping", description="Check bot latency")
async def ping(interaction: discord.Interaction):
    latency = round(bot.latency * 1000)
    await interaction.response.send_message(f"Pong! Latency: {latency}ms")

@bot.tree.command(name="registro", description="Registrarse en el bot")
async def registro(interaction: discord.Interaction, nombre: str = None):
    users = load_users()
    user_id = str(interaction.user.id)

    if user_id in users:
        await interaction.response.send_message("¡Ya estás registrado!", ephemeral=True)
        return

    # Use provided name or Discord username
    display_name = nombre if nombre else interaction.user.display_name

    users[user_id] = {
        "nombre": display_name,
        "discord_user": interaction.user.name,
        "fecha_registro": datetime.now().isoformat(),
        "servidor": interaction.guild.name if interaction.guild else "DM"
    }

    save_users(users)

    embed = discord.Embed(
        title="✅ ¡Registro exitoso!",
        description=f"Bienvenido **{display_name}**",
        color=discord.Color.green()
    )
    embed.add_field(name="Usuario Discord", value=interaction.user.mention, inline=True)
    embed.add_field(name="Fecha", value=datetime.now().strftime("%d/%m/%Y %H:%M"), inline=True)

    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="mi_perfil", description="Ver mi información de registro")
async def mi_perfil(interaction: discord.Interaction):
    users = load_users()
    user_id = str(interaction.user.id)

    if user_id not in users:
        await interaction.response.send_message("No estás registrado. Usa `/registro` para registrarte.", ephemeral=True)
        return

    user_data = users[user_id]

    embed = discord.Embed(
        title="📋 Tu Perfil",
        color=discord.Color.blue()
    )
    embed.add_field(name="Nombre", value=user_data["nombre"], inline=True)
    embed.add_field(name="Usuario Discord", value=f"@{user_data['discord_user']}", inline=True)
    embed.add_field(name="Fecha de Registro", value=user_data["fecha_registro"][:10], inline=True)
    embed.add_field(name="Servidor de Registro", value=user_data["servidor"], inline=True)

    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="usuarios_registrados", description="Ver lista de usuarios registrados (solo administradores)")
async def usuarios_registrados(interaction: discord.Interaction):
    # Check if user has administrator permissions
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message("Solo los administradores pueden ver esta información.", ephemeral=True)
        return

    users = load_users()

    if not users:
        await interaction.response.send_message("No hay usuarios registrados.", ephemeral=True)
        return

    embed = discord.Embed(
        title="👥 Usuarios Registrados",
        description=f"Total: {len(users)} usuarios",
        color=discord.Color.gold()
    )

    # Show first 10 users to avoid message limit
    count = 0
    for user_id, data in users.items():
        if count >= 10:
            embed.add_field(name="...", value=f"Y {len(users) - 10} usuarios más", inline=False)
            break

        embed.add_field(
            name=data["nombre"],
            value=f"@{data['discord_user']}\nRegistrado: {data['fecha_registro'][:10]}",
            inline=True
        )
        count += 1

    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="verificar_roblox", description="Verificar tu cuenta de Roblox y obtener rol Civil")
async def verificar_roblox(interaction: discord.Interaction, usuario_roblox: str):
    # Check if user is already verified
    users = load_users()
    user_id = str(interaction.user.id)

    if user_id in users and users[user_id].get('roblox_verified'):
        await interaction.response.send_message(
            "¡Ya tienes tu cuenta de Roblox verificada!", 
            ephemeral=True
        )
        return

    await interaction.response.defer()

    # Get Roblox user info
    roblox_info = await get_roblox_user_info(usuario_roblox)

    if not roblox_info:
        await interaction.followup.send(
            f"❌ No se pudo encontrar el usuario de Roblox: **{usuario_roblox}**\n"
            "Verifica que el nombre de usuario sea correcto.",
            ephemeral=True
        )
        return

    # Update user data
    if user_id not in users:
        users[user_id] = {
            "nombre": interaction.user.display_name,
            "discord_user": interaction.user.name,
            "fecha_registro": datetime.now().isoformat(),
            "servidor": interaction.guild.name if interaction.guild else "DM"
        }

    users[user_id]["roblox_username"] = roblox_info['username']
    users[user_id]["roblox_id"] = roblox_info['id']
    users[user_id]["roblox_display_name"] = roblox_info['display_name']
    users[user_id]["roblox_verified"] = True
    users[user_id]["fecha_verificacion"] = datetime.now().isoformat()

    save_users(users)

    # Assign Civil role
    async def assign_civil_role(member: discord.Member, guild: discord.Guild):
        civil_role = discord.utils.get(guild.roles, name="Civil")
        if civil_role:
            try:
                await member.add_role(civil_role)
                return civil_role
            except discord.Forbidden:
                print(f"No tengo permisos para asignar el rol Civil en {guild.name}")
                return None
            except discord.HTTPException as e:
                print(f"Error al asignar el rol Civil en {guild.name}: {e}")
                return None
        else:
            print(f"No se encontró el rol Civil en {guild.name}")
            return None

    civil_role = None
    if interaction.guild:
        civil_role = await assign_civil_role(interaction.user, interaction.guild)

    # Create success embed
    embed = discord.Embed(
        title="✅ ¡Verificación de Roblox Exitosa!",
        description=f"Tu cuenta ha sido verificada correctamente",
        color=discord.Color.green()
    )

    embed.add_field(
        name="👤 Usuario de Roblox",
        value=f"**{roblox_info['username']}**\n`ID: {roblox_info['id']}`",
        inline=True
    )

    embed.add_field(
        name="🎮 Usuario de Discord",
        value=interaction.user.mention,
        inline=True
    )

    if civil_role:
        embed.add_field(
            name="🏷️ Rol Asignado",
            value=f"{civil_role.mention} - Civil",
            inline=False
        )

    embed.set_footer(text="¡Ahora tienes acceso completo al servidor!")

    await interaction.followup.send(embed=embed)

@bot.tree.command(name="mi_verificacion", description="Ver mi estado de verificación de Roblox")
async def mi_verificacion(interaction: discord.Interaction):
    users = load_users()
    user_id = str(interaction.user.id)

    if user_id not in users:
        await interaction.response.send_message(
            "No estás registrado. Usa `/registro` primero.",
            ephemeral=True
        )
        return

    user_data = users[user_id]

    embed = discord.Embed(
        title="📋 Mi Verificación",
        color=discord.Color.blue()
    )

    embed.add_field(name="Discord", value=interaction.user.mention, inline=True)
    embed.add_field(name="Nombre", value=user_data["nombre"], inline=True)

    if user_data.get('roblox_verified'):
        embed.add_field(
            name="🎮 Roblox Verificado",
            value=f"✅ **{user_data['roblox_username']}**\n"
                  f"ID: `{user_data['roblox_id']}`\n"
                  f"Verificado: {user_data['fecha_verificacion'][:10]}",
            inline=False
        )

        # Check if user has Civil role
        if interaction.guild:
            civil_role = discord.utils.get(interaction.guild.roles, name="Civil")
            if civil_role and civil_role in interaction.user.roles:
                embed.add_field(
                    name="🏷️ Rol Actual",
                    value=f"{civil_role.mention} - Civil",
                    inline=True
                )
    else:
        embed.add_field(
            name="🎮 Roblox",
            value="❌ No verificado\nUsa `/verificar_roblox` para verificarte",
            inline=False
        )

    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="usuarios_verificados", description="Ver usuarios verificados de Roblox (solo admin)")
async def usuarios_verificados(interaction: discord.Interaction):
    if not interaction.user.guild_permissions.administrator:
        await interaction.response.send_message(
            "Solo los administradores pueden ver esta información.",
            ephemeral=True
        )
        return

    users = load_users()
    verified_users = {k: v for k, v in users.items() if v.get('roblox_verified')}

    if not verified_users:
        await interaction.response.send_message(
            "No hay usuarios verificados con Roblox.",
            ephemeral=True
        )
        return

    embed = discord.Embed(
        title="🎮 Usuarios Verificados con Roblox",
        description=f"Total: {len(verified_users)} usuarios",
        color=discord.Color.gold()
    )

    count = 0
    for user_id, data in verified_users.items():
        if count >= 10:
            embed.add_field(
                name="...",
                value=f"Y {len(verified_users) - 10} usuarios más",
                inline=False
            )
            break

        embed.add_field(
            name=f"👤 {data['nombre']}",
            value=f"Discord: @{data['discord_user']}\n"
                  f"Roblox: **{data['roblox_username']}**\n"
                  f"Verificado: {data['fecha_verificacion'][:10]}",
            inline=True
        )
        count += 1

    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="m", description="Menú rápido de comandos")
async def menu_rapido(interaction: discord.Interaction):
    embed = discord.Embed(
        title="⚡ Menú Rápido",
        description="Comandos más usados",
        color=discord.Color.blurple()
    )

    embed.add_field(
        name="🔥 Comandos Populares",
        value="`/hello` - Saludo\n"
              "`/ping` - Latencia\n"
              "`/registro` - Registrarse\n"
              "`/verificar_roblox` - Verificar Roblox",
        inline=True
    )

    embed.add_field(
        name="🎮 Roblox",
        value="`/verificar_roblox` - Verificar Roblox\n"
              "`/perfil_roblox` - Ver perfil Roblox",
        inline=True
    )

    embed.add_field(
        name="📋 Más Opciones",
        value="`/mi_verificacion` - Mi verificación\n"
              "`/menu` - Menú completo\n"
              "`/usuarios_verificados` - Lista verificados (admin)",
        inline=True
    )

    embed.set_footer(text="Usa /menu para ver todos los comandos")

    await interaction.response.send_message(embed=embed, ephemeral=True)

@bot.tree.command(name="menu", description="Ver todos los comandos disponibles")
async def menu(interaction: discord.Interaction):
    embed = discord.Embed(
        title="📋 Menú de Comandos",
        description="Lista de todos los comandos disponibles del bot",
        color=discord.Color.purple()
    )

    # General commands
    embed.add_field(
        name="🔧 Comandos Generales",
        value="`/hello` - Saluda al usuario\n"
              "`/ping` - Verifica la latencia del bot\n"
              "`/m` - Menú rápido\n"
              "`/menu` - Muestra este menú completo",
        inline=False
    )

    # Registration commands
    embed.add_field(
        name="👤 Sistema de Registro",
        value="`/registro [nombre]` - Registrarse en el bot\n"
              "`/mi_perfil` - Ver tu información de registro",
        inline=False
    )

    # Roblox verification
    embed.add_field(
        name="🎮 Verificación de Roblox",
        value="`/verificar_roblox [usuario]` - Verificar cuenta de Roblox y obtener rol Civil\n"
              "`/mi_verificacion` - Ver tu estado de verificación",
        inline=False
    )

    # Admin commands
    embed.add_field(
        name="🛡️ Comandos de Administrador",
        value="`/usuarios_registrados` - Ver todos los usuarios registrados\n"
              "`/usuarios_verificados` - Ver usuarios verificados con Roblox",
        inline=False
    )

    # Additional info
    embed.add_field(
        name="💡 Información Adicional",
        value="• Los comandos se usan con `/` seguido del nombre\n"
              "• Algunos comandos requieren permisos de administrador\n"
              "• Escribe `hola` en el chat para un saludo rápido",
        inline=False
    )

    embed.set_footer(text="¡Disfruta usando el bot! 🤖")

    await interaction.response.send_message(embed=embed)

@bot.tree.command(name="desvincular_roblox", description="Desvincular tu cuenta de Roblox y remover rol Civil")
async def desvincular_roblox(interaction: discord.Interaction):
    users = load_users()
    user_id = str(interaction.user.id)

    if user_id not in users:
        await interaction.response.send_message(
            "No estás registrado en el sistema.",
            ephemeral=True
        )
        return

    user_data = users[user_id]

    if not user_data.get('roblox_verified'):
        await interaction.response.send_message(
            "No tienes una cuenta de Roblox verificada para desvincular.",
            ephemeral=True
        )
        return

    # Store Roblox info before removing
    roblox_username = user_data.get('roblox_username', 'Desconocido')

    # Remove Roblox verification data
    user_data.pop('roblox_username', None)
    user_data.pop('roblox_id', None)
    user_data.pop('roblox_display_name', None)
    user_data.pop('roblox_verified', None)
    user_data.pop('fecha_verificacion', None)

    save_users(users)

    # Try to remove Civil role
    role_removed = False
    if interaction.guild:
        civil_role = discord.utils.get(interaction.guild.roles, name="Civil")
        if civil_role and civil_role in interaction.user.roles:
            try:
                await interaction.user.remove_roles(civil_role)
                role_removed = True
            except discord.Forbidden:
                await interaction.response.send_message(
                    "⚠️ Tu cuenta de Roblox ha sido desvinculada, pero no tengo permisos para remover el rol Civil.",
                    ephemeral=True
                )
                return
            except discord.HTTPException as e:
                await interaction.response.send_message(
                    f"⚠️ Tu cuenta de Roblox ha sido desvinculada, pero hubo un error al remover el rol: {e}",
                    ephemeral=True
                )
                return

    # Create success embed
    embed = discord.Embed(
        title="✅ Cuenta de Roblox Desvinculada",
        description="Tu cuenta de Roblox ha sido desvinculada exitosamente",
        color=discord.Color.orange()
    )

    embed.add_field(
        name="👤 Usuario Discord",
        value=interaction.user.mention,
        inline=True
    )

    embed.add_field(
        name="🎮 Roblox Desvinculado",
        value=f"**{roblox_username}**",
        inline=True
    )

    changes_made = []
    if role_removed:
        changes_made.append("✅ Rol 'Civil' removido")
    changes_made.append("✅ Verificación de Roblox eliminada")

    embed.add_field(
        name="🔄 Cambios Realizados",
        value="\n".join(changes_made),
        inline=False
    )

    embed.add_field(
        name="💡 Información",
        value="Puedes volver a verificarte usando `/verificar_roblox` cuando quieras",
        inline=False
    )

    embed.set_footer(text="¡Desvinculación completada!")

    await interaction.response.send_message(embed=embed)

# Traditional ! commands
@bot.command(name='hello')
async def hello_traditional(ctx):
    await ctx.send(f"¡Hola {ctx.author.mention}!")

@bot.command(name='ping')
async def ping_traditional(ctx):
    latency = round(bot.latency * 1000)
    await ctx.send(f"Pong! Latency: {latency}ms")

@bot.command(name='registro')
async def registro_traditional(ctx, *, nombre=None):
    users = load_users()
    user_id = str(ctx.author.id)

    if user_id in users:
        await ctx.send("¡Ya estás registrado!")
        return

    display_name = nombre if nombre else ctx.author.display_name

    users[user_id] = {
        "nombre": display_name,
        "discord_user": ctx.author.name,
        "fecha_registro": datetime.now().isoformat(),
        "servidor": ctx.guild.name if ctx.guild else "DM"
    }

    save_users(users)

    embed = discord.Embed(
        title="✅ ¡Registro exitoso!",
        description=f"Bienvenido **{display_name}**",
        color=discord.Color.green()
    )
    embed.add_field(name="Usuario Discord", value=ctx.author.mention, inline=True)
    embed.add_field(name="Fecha", value=datetime.now().strftime("%d/%m/%Y %H:%M"), inline=True)

    await ctx.send(embed=embed)

@bot.command(name='perfil')
async def perfil_traditional(ctx):
    users = load_users()
    user_id = str(ctx.author.id)

    if user_id not in users:
        await ctx.send("No estás registrado. Usa `!registro` para registrarte.")
        return

    user_data = users[user_id]

    embed = discord.Embed(
        title="📋 Tu Perfil",
        color=discord.Color.blue()
    )
    embed.add_field(name="Nombre", value=user_data["nombre"], inline=True)
    embed.add_field(name="Usuario Discord", value=f"@{user_data['discord_user']}", inline=True)
    embed.add_field(name="Fecha de Registro", value=user_data["fecha_registro"][:10], inline=True)
    embed.add_field(name="Servidor de Registro", value=user_data["servidor"], inline=True)

    await ctx.send(embed=embed)

@bot.command(name='verificar')
async def verificar_traditional(ctx, *, username=None):
    if not username:
        await ctx.send("Uso: `!verificar <nombre_usuario_roblox>`")
        return

    users = load_users()
    user_id = str(ctx.author.id)

    if user_id not in users:
        await ctx.send("Primero debes registrarte usando `!registro`")
        return

    # Check if already verified
    if users[user_id].get("roblox", {}).get("verificado"):
        await ctx.send("¡Ya tienes tu cuenta de Roblox verificada!")
        return

    # Get Roblox user info
    roblox_info = await get_roblox_user_info(username)

    if not roblox_info:
        await ctx.send("❌ No se encontró el usuario de Roblox. Verifica que el nombre de usuario sea correcto.")
        return

    if roblox_info["is_banned"]:
        await ctx.send("❌ Esta cuenta de Roblox está baneada y no puede ser verificada.")
        return

    # Save Roblox info to user data
    users[user_id]["roblox"] = {
        "id": roblox_info["id"],
        "username": roblox_info["username"],
        "display_name": roblox_info["display_name"],
        "verificado": True,
        "fecha_verificacion": datetime.now().isoformat()
    }

    save_users(users)

    # Assign Civil role and change nickname
    role_assigned = False
    nickname_changed = False

    if ctx.guild:
        # Try to assign Civil role
        civil_role = discord.utils.get(ctx.guild.roles, name="Civil")
        if civil_role:
            try:
                await ctx.author.add_role(civil_role)
                role_assigned = True
            except discord.Forbidden:
                await ctx.send("⚠️ No tengo permisos para asignar roles.")
            except discord.HTTPException as e:
                await ctx.send(f"⚠️ Error al asignar el rol: {e}")
        else:
            await ctx.send("⚠️ No se encontró el rol 'Civil' en este servidor.")

        # Try to change nickname to Roblox username
        try:
            await ctx.author.edit(nick=roblox_info["username"])
            nickname_changed = True
        except discord.Forbidden:
            await ctx.send("⚠️ No tengo permisos para cambiar nombres.")
        except discord.HTTPException as e:
            await ctx.send(f"⚠️ Error al cambiar el nombre: {e}")

    embed = discord.Embed(
        title="✅ ¡Verificación de Roblox exitosa!",
        description=f"Tu cuenta ha sido vinculada con **{roblox_info['username']}**",
        color=discord.Color.green()
    )
    embed.add_field(name="Usuario Roblox", value=roblox_info["username"], inline=True)
    embed.add_field(name="Nombre de Visualización", value=roblox_info["display_name"], inline=True)
    embed.add_field(name="ID de Roblox", value=str(roblox_info["id"]), inline=True)

    # Show what was done
    changes_made = []
    if role_assigned:
        changes_made.append("✅ Rol 'Civil' asignado")
    if nickname_changed:
        changes_made.append(f"✅ Nombre cambiado a '{roblox_info['username']}'")

    if changes_made:
        embed.add_field(
            name="🔄 Cambios realizados",
            value="\n".join(changes_made),
            inline=False
        )

    embed.set_thumbnail(url=f"https://www.roblox.com/headshot-thumbnail/image?userId={roblox_info['id']}&width=420&height=420&format=png")

    await ctx.send(embed=embed)

@bot.command(name='roblox')
async def roblox_traditional(ctx, user: discord.Member = None):
    target_user = user if user else ctx.author
    users = load_users()
    user_id = str(target_user.id)

    if user_id not in users:
        name = "No estás registrado" if not user else f"{target_user.display_name} no está registrado"
        await ctx.send(name)
        return

    user_data = users[user_id]

    if "roblox" not in user_data:
        name = "No tienes una cuenta de Roblox verificada" if not user else f"{target_user.display_name} no tiene una cuenta de Roblox verificada"
        await ctx.send(name)
        return

    roblox_data = user_data["roblox"]

    embed = discord.Embed(
        title="🎮 Perfil de Roblox",
        color=discord.Color.red()
    )
    embed.add_field(name="Usuario Discord", value=target_user.mention, inline=True)
    embed.add_field(name="Usuario Roblox", value=roblox_data["username"], inline=True)
    embed.add_field(name="Nombre de Visualización", value=roblox_data["display_name"], inline=True)
    embed.add_field(name="ID de Roblox", value=str(roblox_data["id"]), inline=True)

    embed.set_thumbnail(url=f"https://www.roblox.com/headshot-thumbnail/image?userId={roblox_data['id']}&width=420&height=420&format=png")
    embed.set_footer(text=f"Perfil: https://www.roblox.com/users/{roblox_data['id']}/profile")

    await ctx.send(embed=embed)

@bot.command(name='menu')
async def menu_traditional(ctx):
    embed = discord.Embed(
        title="📋 Menú de Comandos",
        description="Comandos disponibles con `!` y `/`",
        color=discord.Color.purple()
    )

    embed.add_field(
        name="🔧 Comandos Generales",
        value="`!hello` / `/hello` - Saluda\n"
              "`!ping` / `/ping` - Latencia\n"
              "`!menu` / `/menu` - Este menú",
        inline=False
    )

    embed.add_field(
        name="👤 Sistema de Registro",
        value="`!registro [nombre]` / `/registro` - Registrarse\n"
              "`!perfil` / `/mi_perfil` - Ver perfil",
        inline=False
    )

    embed.add_field(
        name="🎮 Verificación Roblox (solo /)",
        value="`/verificar_roblox [usuario]` - Verificar Roblox\n"
              "`!roblox [usuario]` / `/perfil_roblox` - Ver perfil Roblox",
        inline=False
    )

    embed.add_field(
        name="🛡️ Admin (solo /)",
        value="`/usuarios_registrados` - Lista usuarios\n"
              "`/usuarios_verificados` - Lista verificados\n"
              "`/m` - Menú rápido",
        inline=False
    )

    embed.set_footer(text="¡Puedes usar ! o / para los comandos! 🤖")

    await ctx.send(embed=embed)

@bot.event
async def on_message(message):
    if message.author == bot.user:
        return

    await bot.process_commands(message)

# Run the bot
if __name__ == "__main__":
    token = os.getenv('DISCORD_BOT_TOKEN')
    if not token:
        print("Error: DISCORD_BOT_TOKEN no está configurado en los secrets")
        print("Ve a la pestaña Secrets y agrega tu token de Discord")
    else:
        bot.run(token)