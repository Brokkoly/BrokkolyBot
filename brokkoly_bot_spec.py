import os
import unittest
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, Mock, call, patch

import discord

# The bot reads its configuration and connects to Postgres at import time.
with patch.dict(os.environ, TOKEN="", DATABASE_URL=""), patch("psycopg2.connect"):
    import brokkoly_bot

good_add_string = "!add !labe Labe is good and so is this string"


class MyTestCase(TestCase):
    bot = brokkoly_bot.BrokkolyBot(is_unit_test=True)

    # def test_parse_add_valid(self):
    #     parse_results = brokkoly_bot.parse_add(good_add_string)
    #     self.assertEqual(True, parse_results[0])
    #     self.assertEqual("!labe", parse_results[1])
    #     self.assertEqual("Labe is good and so is this string", parse_results[2])

    def test_add_command_only_letters(self):
        self.assertEqual(brokkoly_bot.CAN_ONLY_CONTAIN_LETTERS_ERROR, self.bot.validate_add("$add", "NEW ENTRY"))
        # self.assertEqual(self.bot.validate_add("asdf","<@449815971897671690>"))

    def test_add_command_protected(self):
        self.assertEqual(brokkoly_bot.PROTECTED_COMMAND_ERROR, self.bot.validate_add("add", "New_value"))

    def test_add_command_value_length(self):
        self.assertEqual(brokkoly_bot.NEW_VALUE_TOO_LONG_ERROR, self.bot.validate_add("asdf",
                                                                                      "12345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890asdf"))
        self.assertNotEqual(brokkoly_bot.NEW_VALUE_TOO_LONG_ERROR, self.bot.validate_add("asdf",
                                                                                         "12345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890"))

    def test_add_command_command_length(self):
        self.assertEqual(brokkoly_bot.EXPECTED_SYNTAX_ERROR, self.bot.validate_add("ad", "New_value"))
        self.assertEqual(brokkoly_bot.COMMAND_TOO_LONG_ERROR,
                         self.bot.validate_add("asdfasdfasdfasdfasdfa", "New_value"))

    def test_add_command_valid(self):
        self.assertEqual(None, self.bot.validate_add("valid", "Valid Value"))


class ExtractEmojiTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.bot = brokkoly_bot.BrokkolyBot(is_unit_test=True)
        self.channel = Mock(id=1, fetch_message=AsyncMock(), send=AsyncMock())
        self.dm = AsyncMock()
        self.message = Mock(content="!extractemoji", reactions=[], channel=self.channel,
                            reference=discord.MessageReference(message_id=2, channel_id=1),
                            author=Mock(dm_channel=self.dm), add_reaction=AsyncMock())

    async def test_reply_extracts_content_and_reactions_without_fetching(self):
        reaction = SimpleNamespace(emoji=SimpleNamespace(animated=True, id=456))
        self.message.reference.resolved = SimpleNamespace(content="<:wave:123>", reactions=[reaction])

        await self.bot.handle_extract_emoji(self.message)

        self.channel.fetch_message.assert_not_awaited()
        self.assertEqual(self.dm.send.await_args_list, [
            call("https://cdn.discordapp.com/emojis/123.png"),
            call("https://cdn.discordapp.com/emojis/456.gif"),
        ])
        self.message.add_reaction.assert_awaited_once_with("📧")

    async def test_unresolved_reply_fetches_original_in_same_channel(self):
        self.channel.fetch_message.return_value = SimpleNamespace(content="<a:dance:789>", reactions=[])

        await self.bot.handle_extract_emoji(self.message)

        self.channel.fetch_message.assert_awaited_once_with(2)
        self.dm.send.assert_awaited_once_with("https://cdn.discordapp.com/emojis/789.gif")

    async def test_deleted_reply_reports_failure_without_sending_a_receipt(self):
        self.message.reference.resolved = discord.DeletedReferencedMessage(self.message.reference)

        await self.bot.handle_extract_emoji(self.message)

        self.channel.fetch_message.assert_not_awaited()
        self.channel.send.assert_awaited_once()
        self.dm.send.assert_not_awaited()
        self.message.add_reaction.assert_not_awaited()

    async def test_inaccessible_reply_reports_failure_without_sending_a_receipt(self):
        self.channel.fetch_message.side_effect = discord.Forbidden(Mock(status=403, reason="Forbidden"), "")

        await self.bot.handle_extract_emoji(self.message)

        self.channel.send.assert_awaited_once()
        self.dm.send.assert_not_awaited()
        self.message.add_reaction.assert_not_awaited()

    async def test_reply_from_another_channel_is_not_fetched(self):
        self.message.reference = discord.MessageReference(message_id=2, channel_id=3)

        await self.bot.handle_extract_emoji(self.message)

        self.channel.fetch_message.assert_not_awaited()
        self.channel.send.assert_awaited_once()
        self.dm.send.assert_not_awaited()

    async def test_inline_emoji_takes_precedence_over_reply(self):
        self.message.content += " <:wave:123>"

        await self.bot.handle_extract_emoji(self.message)

        self.channel.fetch_message.assert_not_awaited()
        self.dm.send.assert_awaited_once_with("https://cdn.discordapp.com/emojis/123.png")

    async def test_message_link_takes_precedence_over_reply(self):
        self.message.content += " https://discord.com/channels/1/2/3"
        linked = SimpleNamespace(content="<:wave:123>", reactions=[])
        self.bot.get_message_from_url = AsyncMock(return_value=linked)

        await self.bot.handle_extract_emoji(self.message)

        self.channel.fetch_message.assert_not_awaited()
        self.dm.send.assert_awaited_once_with("https://cdn.discordapp.com/emojis/123.png")


if __name__ == '__main__':
    unittest.main()
